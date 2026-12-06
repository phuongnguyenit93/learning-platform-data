# Azure Managed Identity and VM Environment Metadata in Spring Vault

## 1. Objectives and Context

When a Java application running on an **Azure Virtual Machine (VM)** needs to call **HashiCorp Vault**, a critical question arises: where does the application obtain an identity that Vault trusts without baking a Vault token or password into configuration files?

**Azure managed identity** solves the workload identity provisioning side. Azure attaches an identity managed by Microsoft Entra ID to an Azure resource; a process inside the VM can request an **access token** for that identity through the **Azure Instance Metadata Service (IMDS)**. Vault provides an **Azure authentication method** to verify the token and bind the identity to a role, then issue a **Vault token**. In Spring Vault, `AzureMsiAuthentication` handles the authentication chain; `VaultTemplate` uses the Vault token to interact with KV secrets, Transit encryption, PKI, or other Vault APIs per policy.

This lesson in the **Cloud Authentication** chapter of the **SPRING_VAULT** module focuses on:

- Distinguishing a managed identity, VM metadata, a Microsoft Entra access token, and a Vault token.
- Understanding the exact flow: IMDS → Microsoft Entra → Vault Azure auth → `VaultTemplate`.
- Configuring the VM, Azure auth method, Vault role, and Spring Vault in the proper order.
- Handling differences between system-assigned and user-assigned identities, and between VMs and VM Scale Sets (VMSS).
- Analyzing errors, trust boundaries, token lifecycles, and integration testing approaches.

**Scope:** the primary example uses a Java workload running **directly on an Azure VM**, with HashiCorp Vault separate from Azure Key Vault. On AKS, Azure App Service, or non-VM environments, identity and metadata provisioning mechanisms differ; do not blindly apply the VM IMDS model unchanged.

## 2. Distinguishing Four Entities Involved in Authentication

| Entity | Source and Role | Used Directly to Call HashiCorp Vault KV/Transit/PKI? |
| --- | --- | --- |
| **Managed identity** | Identity managed by Microsoft Entra ID and attached to an Azure resource | No; the identity is the basis for obtaining login proof |
| **IMDS instance metadata** | VM environment data via link-local address: subscription, resource group, VM name, resource ID, etc. | No; contextual data, not a signature or credential |
| **Microsoft Entra access token** (JWT) | Token issued by Azure for the managed identity, carrying issuer, audience, expiry, and identity claims | Not directly; sent as `jwt` in the **Vault Azure auth login** request |
| **Vault client token** | Token issued by Vault after role and identity verification, bound to Vault policies/TTL | **Yes**; Spring Vault includes this token on business requests to Vault |

**Key point:** Spring Vault does not take the Microsoft Entra token and send it directly as `X-Vault-Token`. The Azure token is used to **exchange for a Vault token** at `auth/azure/login`; the new Vault token carries permissions governed by **Vault policies**.

At the same time, **Azure RBAC** and **Vault ACL policies** solve two different layers. Azure RBAC can grant the Vault auth plugin permission to read Azure Resource Manager when resource verification is needed; Vault policies decide whether the workload can read `secret/data/orders` or use `transit/encrypt/orders`.

## 3. Managed Identity on a Virtual Machine

### 3.1. System-Assigned vs. User-Assigned

| Criterion | System-Assigned Managed Identity | User-Assigned Managed Identity |
| --- | --- | --- |
| Lifecycle | Tied to one Azure resource, typically deleted when the resource/identity is removed | Independent identity resource that can persist across VM changes |
| Attaching to workload | Enable identity on the VM | Create a standalone identity and attach it to one or more supported VMs/resources |
| Selecting identity on IMDS call | Can use default identity when unambiguous | When a VM has multiple user-assigned identities, the target identity must be specified explicitly |
| Permissions | Permissions of the service principal representing the identity | Permissions of the service principal representing the chosen identity |
| Deployment risk | Identity lost when resource lifecycle ends | Using the wrong identity if multiple identities are attached or selection is inaccurate |

Selection parameters on the **IMDS token endpoint** include `client_id`, `object_id`, or `msi_res_id` per Microsoft's API. **Client/application ID**, **object/principal ID**, and **Azure resource ID** are distinct identifier types; never swap them.

A specific detail about Spring Vault: the `AzureMsiAuthenticationOptions` builder exposes `role(...)`, `path(...)`, `vmEnvironment(...)`, `instanceMetadataUri(...)`, and `identityTokenServiceUri(...)`. **This builder has no `clientId(...)` method to select a user-assigned identity**. For VMs attached to multiple identities, verify your version's support and design a mechanism to select the right identity token (e.g., a verified integration configuration/setup) before going to production. Do not assume that setting `client_id` on the Vault auth plugin is enough to pick an identity on the VM: that is **Vault-side configuration**, not the workload's IMDS selector.

### 3.2. A VM Having a Managed Identity Does Not Mean Vault Accepts It

All of the following conditions must hold **simultaneously**:

1. The identity is enabled/attached on the VM and IMDS can issue an access token for the right identity/audience.
2. Vault has enabled the `azure` auth method and configured the matching tenant/resource/audience.
3. The Vault role binds the appropriate identity and Azure scope; metadata/claims must match.
4. The Vault auth plugin itself has an authentication method and Azure API lookup permissions when the role checks resource details.
5. The Vault role assigns the right token policies; policies permit the exact API paths the app calls.

No single step automatically grants read access to all KV secrets merely because a VM has a managed identity.

## 4. Azure Instance Metadata Service (IMDS)

IMDS is a metadata service at **`169.254.169.254`**, a **non-routable link-local** address; applications access it from inside supported Azure VMs/VMSS instances. IMDS uses **HTTP**, designed for a VM to query its own metadata. This is an intentional exception to using HTTPS over public networks; clients must bypass proxies and send the `Metadata: true` header.

There are **two endpoint types** to distinguish:

| Endpoint | Returns | How Spring Vault Uses It |
| --- | --- | --- |
| `/metadata/instance` | JSON containing `compute.subscriptionId`, `compute.resourceGroupName`, `compute.name`, `compute.resourceId`, and VM/VMSS attributes | Retrieves environment data to include in Vault Azure login when `AzureVmEnvironment` is not configured |
| `/metadata/identity/oauth2/token` | JSON containing `access_token`, `expires_on`, `token_type`, `resource` | Fetches the managed identity's Microsoft Entra access token; `AzureMsiAuthentication` sends the JWT in Vault login |

### 4.1. Reading VM Metadata

Run **only on your test VM**, for example:

```bash
curl --silent --show-error --fail --noproxy '*' \
  -H 'Metadata: true' \
  'http://169.254.169.254/metadata/instance?api-version=2025-04-07' \
  | jq '.compute | {
      subscriptionId, resourceGroupName, name, resourceId, location
    }'
```

Abbreviated example output using fictional IDs:

```json
{
  "subscriptionId": "11111111-2222-3333-4444-555555555555",
  "resourceGroupName": "rg-orders-dev",
  "name": "orders-vm-01",
  "resourceId": "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-orders-dev/providers/Microsoft.Compute/virtualMachines/orders-vm-01",
  "location": "southeastasia"
}
```

These fields tell Vault which subscription/resource group/VM the workload claims to run in. **Metadata alone does not prove identity**: Vault must verify the Azure-signed JWT and corresponding role/claim constraints.

### 4.2. Requesting a Managed Identity Access Token

In Azure public cloud, a common IMDS request is:

```http
GET /metadata/identity/oauth2/token?api-version=2018-02-01&resource=https%3A%2F%2Fmanagement.azure.com%2F HTTP/1.1
Host: 169.254.169.254
Metadata: true
```

The response has the form:

```json
{
  "access_token": "<REDACTED_AZURE_ACCESS_TOKEN>",
  "expires_in": "3599",
  "expires_on": "1893456000",
  "resource": "https://management.azure.com/",
  "token_type": "Bearer"
}
```

These values illustrate structure only and are not a valid token. `resource` determines the token's **audience**. The token sent to Vault must carry an audience accepted by Vault's Azure auth method configuration; `https://management.azure.com/` is a common example for Azure Resource Manager in public cloud. Sovereign/national clouds use dedicated endpoints that must be configured consistently on both sides.

To inspect **only non-sensitive metadata** from the response without printing `access_token`:

```bash
curl --silent --show-error --fail --noproxy '*' \
  -H 'Metadata: true' \
  'http://169.254.169.254/metadata/identity/oauth2/token?api-version=2018-02-01&resource=https%3A%2F%2Fmanagement.azure.com%2F' \
  | jq '{token_type, resource, expires_on}'
```

If the VM has multiple user-assigned identities, IMDS accepts `client_id`/`object_id`/`msi_res_id` to pick an identity; **specify only one appropriate parameter** rather than relying on Azure picking arbitrarily.

Security note: code on the VM that can reach IMDS can request tokens for identities attached to that VM. Install only trusted workloads and restrict IMDS access for untrusted processes/containers when required by your deployment model. Never log access tokens or sensitive JWT claims in logs, traces, or CI output.

### 4.3. IMDS Connectivity Requirements

- IMDS is not a public hostname; calling it from a laptop or a container not running inside a supported VM will normally fail.
- Send `Metadata: true`, omit `X-Forwarded-For`, and bypass proxies.
- The VM needs proper networking using the primary NIC/IP as required by Azure; configure connect/read timeouts.
- IMDS can return `400` for missing headers/parameters; `404` when an endpoint/value does not exist; `410`/`429` when temporarily unavailable or rate-limited; and `5xx` during service errors. Apply bounded retries with backoff for transient errors.
- Never construct IMDS URLs from user-controlled input: doing so creates an SSRF surface through the application backend.

## 5. Authentication Flow: VM → Vault → Secrets API

```mermaid
sequenceDiagram
    autonumber
    participant App as Java Application
    participant Spring as AzureMsiAuthentication
    participant IMDS as Azure IMDS
    participant Entra as Microsoft Entra ID
    participant VA as Vault Azure auth
    participant ARM as Azure Resource Manager
    participant API as Vault KV/Transit/PKI

    App->>Spring: SessionManager needs Vault token
    Spring->>IMDS: GET /metadata/instance
    IMDS-->>Spring: subscription, resource group, VM name
    Spring->>IMDS: GET /metadata/identity/oauth2/token
    IMDS->>Entra: Authenticate managed identity (Azure service)
    Entra-->>IMDS: Signed access token (JWT)
    IMDS-->>Spring: Azure access token
    Spring->>VA: POST /auth/azure/login (role, jwt, VM metadata)
    VA->>VA: Validate signature, issuer, audience, claims, and role
    opt Role requires Azure resource verification
        VA->>ARM: Inspect resource metadata
        ARM-->>VA: Matching resource data/authorization
    end
    VA-->>Spring: Vault token + policy + TTL
    Spring-->>App: Vault token via SessionManager
    App->>API: Request + X-Vault-Token
    API-->>App: Secret / ciphertext / certificate or ACL error
```

The diagram depicts the logical sequence; internal Azure requests and actual request counts may vary by configuration, version, and caching. `AzureMsiAuthentication` uses **IMDS to obtain credentials** and calls **Vault login**; `SessionManager` handles reusing or renewing the Vault token. When many KV requests hit the same workload, there is no need to re-authenticate with Azure/Vault on each request while the current session remains valid.

The Vault request format above is essentially:

```http
POST /v1/auth/azure/login HTTP/1.1
Content-Type: application/json

{
  "role": "orders-azure-vm",
  "jwt": "<AZURE_MANAGED_IDENTITY_JWT>",
  "subscription_id": "11111111-2222-3333-4444-555555555555",
  "resource_group_name": "rg-orders-dev",
  "vm_name": "orders-vm-01"
}
```

`role` and `jwt` are required fields. For roles with constraints checking Azure resource attributes, Vault typically requires subscription/resource group and `vm_name` or `vmss_name`; roles bound only to service principals/groups might not require all of those fields. The `azure` mount path in the example is the **default** and can be changed when an organization runs multiple auth mounts.

## 6. Preparing Azure and Configuring Vault

This section illustrates test environment configuration and explains security decisions. Assume the operator has Azure configuration permissions and admin permissions on a test Vault auth method.

### 6.1. Step 1 — Attach an Identity to the VM

In Azure, enable a **System-assigned managed identity** for `orders-vm-01` or explicitly attach a user-assigned identity. Verify the VM can read metadata and request a token for the target resource/audience. Record:

- Microsoft Entra **tenant ID**.
- The VM's Azure **subscription ID** and **resource group**.
- **VM name** or **VM scale set name**, depending on deployment type.
- **Service principal object ID** of the managed identity for Vault role binding. Do not confuse it with the app/client ID.
- The Azure endpoint matching your public or national cloud environment.

### 6.2. Step 2 — Enable and Configure the Azure Auth Method in Vault

```bash
# Enable the Azure auth method at the default mount; run once.
vault auth enable azure
```

Vault's Azure auth plugin also needs to verify identities and, for certain bindings, query Azure Resource Manager. **This is the Vault auth plugin's own credential/identity**, distinct from the application VM's identity.

For example, when the **Vault server also runs on Azure** with a managed identity granted appropriate Azure permissions, Vault can use an MSI-style configuration:

```bash
vault write auth/azure/config \
  tenant_id="<ENTRA_TENANT_ID>" \
  resource="https://management.azure.com/" \
  auth_type="msi"
```

When Vault runs outside Azure, operators must configure how the Vault auth plugin accesses Azure APIs, such as a least-privilege service principal credential or workload identity federation supported by that Vault version. **Never copy client secrets into source code, shell history, docs, or logs**; use your organization's secure secret distribution channel. A working auth plugin configuration **does not** replace attaching an identity to the VM.

Depending on the Vault release, `auth_type` and credential syntax can vary; use parameters compatible with your actual Vault version.

### 6.3. Step 3 — Create a Least-Privilege Policy for the Application

Suppose the workload only needs to read a KV v2 secret at mount `secret`, path `orders`:

```hcl
path "secret/data/orders" {
  capabilities = ["read"]
}
```

The operator writes this policy under the name `orders-vault-read` in Vault. Adding Transit or PKI permissions requires **separate policy paths** with matching capabilities; never grant Vault-wide wildcard permissions or root tokens just to simplify configuration.

### 6.4. Step 4 — Create an Azure Auth Role Bound to the Workload

```bash
vault write auth/azure/role/orders-azure-vm \
  token_policies="orders-vault-read" \
  bound_service_principal_ids="<MANAGED_IDENTITY_SERVICE_PRINCIPAL_OBJECT_ID>" \
  bound_subscription_ids="<AZURE_SUBSCRIPTION_ID>" \
  bound_resource_groups="rg-orders-dev" \
  token_ttl="30m"
```

**Verify TTL/token policy field names against your Vault version:** the Azure auth role API supports policy/TTL fields per auth method and token parameter conventions. This sample shows intended configuration; operators inspect the saved role via `vault read auth/azure/role/orders-azure-vm`.

Meaning of each binding:

| Binding | Purpose |
| --- | --- |
| `bound_service_principal_ids` | Accepts only the chosen managed identity's service principal; current docs require this **or** `bound_group_ids` |
| `bound_subscription_ids` | Restricts which subscriptions can log in with the role |
| `bound_resource_groups` | Restricts the resource group of the VM/identity source |
| `bound_locations` | Optionally restricts the Azure region if needed |
| `token_policies` | Vault ACL policies attached to the **Vault token** after login |
| `token_ttl` | Initial TTL of the Vault token issued by the role, subject to Vault limits |

Specifically: when adding bindings based on resource attributes, Vault may need Azure APIs to cross-check the VM against claims and role constraints. Missing `Microsoft.Compute/virtualMachines/*/read` or related resource read permissions in Azure can cause login to fail even when the app's managed identity successfully acquired a JWT. Azure resource read permissions must be granted to **the identity/credential Vault's auth plugin uses to call ARM**, scoped to the resources needing verification.

### 6.5. Vault Roles and Policies Are Not Azure RBAC

When a workload reads `secret/data/orders`:

1. Azure verifies the managed identity and issues a JWT.
2. Vault's Azure auth method checks role bindings and issues a **Vault token**.
3. Vault's KV engine checks the token's **Vault policy** against the requested path.
4. Azure RBAC on the VM **does not directly** govern Vault KV read rights. Azure RBAC is only involved when Vault needs to call Azure APIs.

Likewise, the same Vault token can be used for Transit and PKI **if** policies grant permissions on those exact endpoints. A managed identity does not grant those automatically.

## 7. Integrating in a Java Application with Spring Vault

### 7.1. Configuring `AzureMsiAuthentication`

Spring Vault provides `AzureMsiAuthentication`, a `ClientAuthentication` implementation that obtains VM environment metadata and an Azure identity token, then logs in to Vault. The example below illustrates **Spring Vault 4.1.x**, which has a constructor accepting `VaultClient`; for Spring Vault 3.x/4.0 or other versions, check the matching constructor in the API docs rather than guessing.

```java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.AzureMsiAuthentication;
import org.springframework.vault.authentication.AzureMsiAuthenticationOptions;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.config.AbstractVaultConfiguration;

@Configuration
public class VaultAzureConfiguration extends AbstractVaultConfiguration {

    @Override
    public VaultEndpoint vaultEndpoint() {
        return VaultEndpoint.from(
            URI.create("https://vault.example.internal:8200"));
    }

    @Override
    public ClientAuthentication clientAuthentication() {
        AzureMsiAuthenticationOptions options =
            AzureMsiAuthenticationOptions.builder()
                .role("orders-azure-vm")
                .build();

        return new AzureMsiAuthentication(options, vaultClient());
    }
}
```

**How it works:** Spring Vault uses `SessionManager` to acquire and reuse the Vault token. When login is required, `AzureMsiAuthentication` queries IMDS for the VM environment (if not already provided) and the Azure managed identity access token, then sends a request to `auth/azure/login`. Vault's API issues the application a Vault token with policies and TTL per role.

`AzureMsiAuthenticationOptions.builder().role(...)` is the **Vault Azure auth role name**, not the VM name, Azure RBAC role name, or managed identity ID.

If your organization mounts the auth method at a different path, such as `auth/cloud-azure`, configure `.path("cloud-azure")` consistently with Vault. Do not prepend `auth/` or append `/login` to the path value without checking the builder contract.

### 7.2. When Specifying VM Metadata Explicitly

By default, if no VM environment is passed, Spring Vault queries IMDS. You can explicitly supply metadata intentionally when writing tests or in environments with stable attributes:

```java
import org.springframework.vault.authentication.AzureVmEnvironment;
import org.springframework.vault.authentication.AzureMsiAuthenticationOptions;

AzureMsiAuthenticationOptions options =
    AzureMsiAuthenticationOptions.builder()
        .role("orders-azure-vm")
        .vmEnvironment(new AzureVmEnvironment(
            "11111111-2222-3333-4444-555555555555",
            "rg-orders-dev",
            "orders-vm-01"))
        .build();
```

Configuring `vmEnvironment(...)` **only replaces the VM metadata query**. It **does not** create a managed identity, produce a valid JWT, or let an app running on a laptop impersonate an Azure VM. `AzureMsiAuthentication` must still reach the identity token service to fetch a real JWT. If VM attributes change (autoscaling, redeploys, renames, different subscription/resource group), hardcoding metadata causes errors or mismatches; normally let IMDS return each instance's actual metadata.

### 7.3. Using the Vault Token for KV Secrets

After authentication, business code does not need to deal with Azure JWTs:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecretAccess {

    private final VaultOperations vault;

    public OrdersSecretAccess(VaultOperations vault) {
        this.vault = vault;
    }

    public void verifyKvAccess() {
        // KV v2: mount "secret", logical key "orders"
        // Use the API path "secret/data/orders".
        VaultResponse response = vault.read("secret/data/orders");
        if (response == null) {
            throw new IllegalStateException("Secret path not found");
        }
        // Never log the response: it may contain sensitive data.
    }
}
```

In this example, `VaultOperations` is managed by Spring. Every `read` request uses the Vault token provided by `SessionManager`. For KV v2, you can alternatively use `opsForKeyValue("secret", KV_2)` for engine-aware APIs. Never pass the Azure JWT in `X-Vault-Token` or print tokens to logs.

When using **Spring Cloud Vault** to load secrets into configuration very early, authentication can run during ConfigData bootstrap; configure properties specifically for your Spring Cloud Vault version. The Java example above targets **Spring Vault core**.

## 8. Cases Where VM Metadata Semantics Are Misunderstood

### 8.1. VM Scale Sets

With **VMSS**, a role or login may require `vmss_name` instead of `vm_name`; the two fields are not interchangeable. In Spring Vault, `AzureVmEnvironment` supports the scale set field in its API, though you must verify VMSS orchestration mode (Uniform/Flexible) and matching Azure claims.

```java
AzureVmEnvironment scaleSetEnvironment =
    new AzureVmEnvironment(
        "<SUBSCRIPTION_ID>",
        "rg-orders-prod",
        "orders-vmss-instance-name",
        "orders-vmss");
```

When using VMSS, never hardcode the same VM name across all instances. Read metadata inside **each instance** and ensure `vm_name`/`vmss_name` choices match HashiCorp Vault Azure auth login expectations.

### 8.2. VM Identity vs. Vault Server Identity

If Vault runs on an Azure VM and Vault's auth plugin itself uses a managed identity to call Azure APIs, there are **two separate identities**:

- **Application VM identity**: used to request a JWT to log in to Vault.
- **Vault server identity**: used to authenticate to Azure APIs when Vault must read Azure resource metadata.

These two identities have different roles and permissions. Do not grant broad Azure ARM read access to the application workload just because Vault's auth plugin needs to inspect metadata, and avoid sharing a single identity carrying both services' full permissions unnecessarily.

### 8.3. Metadata Is Context; the Token Is the Proof

VM JSON fields can be declared by the application in the login body; a caller could alter `vm_name` or `resource_group_name`. Vault must validate those details against the **JWT signature, Azure claims**, and when needed, Azure Resource Manager. Never treat client-submitted metadata as verified proof.

Claims such as `xms_mirid` or `xms_az_rid` play a role in Vault's Azure resource identity binding; claim presence and structure vary between system-assigned/user-assigned identities and resources/audiences. A token requested for an arbitrary `api://...` audience might lack the VM claims Vault requires. Align auth method/role configuration with the actual token type rather than dropping role bindings to bypass errors.

## 9. Token Lifecycles and Deployment Strategy

### 9.1. Two Independent TTLs

| Token | Who Issues It and Where Is It Used? | When Does It Need Refreshing? |
| --- | --- | --- |
| **Azure access token/JWT** | Issued by Microsoft Entra ID via managed identity/IMDS, used for Vault Azure login | When a new Vault login is needed and the prior JWT is expired/invalid |
| **Vault token** | Issued by Vault after role match, used for KV/Transit/PKI | Can be renewed (`renew-self`) if renewable and within limits; otherwise must re-login |

Example: the workload calls IMDS at 10:00, gets an Azure JWT, logs in to Vault, and receives a Vault token with a 30-minute TTL. When the app reads KV at 10:05 and 10:10, it typically uses **the same Vault token**. Renewing the Vault token near 10:30 **does not require** requesting a new Azure JWT. Only when a fresh Vault login is needed does the client require a valid JWT for the auth request.

`LifecycleAwareSessionManager` manages the Vault token lifecycle based on TTL/renewability metadata and configuration. The standard pattern when extending `AbstractVaultConfiguration` is using the session manager managed by Spring Vault. Never instantiate a new `AzureMsiAuthentication` and `VaultTemplate` on every HTTP request, as that causes login storms and loses token lifecycle control.

### 9.2. Re-Login Scenarios

- VM restart or application restart clears in-process caches/sessions: the next token acquisition may call IMDS and Vault login again.
- Vault token TTL expires, reaches max TTL, or is revoked: if the identity remains valid, the workload can re-login to Vault through the auth mechanism.
- Managed identity removed, tenant changed, or detached from the VM: requesting a new JWT fails.
- Azure role binding or Vault role changed: the JWT may be valid, yet Vault rejects the identity or omits expected policies.
- Vault unavailable or network blocked between VM and Vault: IMDS may still work, while Vault login fails.

**Never include Vault tokens or Azure JWTs in retry logs.** Retry with bounded backoff for transient errors; for `permission denied` caused by role/policy errors, repeated retries with the same credentials will not fix the problem.

## 10. Troubleshooting by Origin

| Symptom | Where to Check First | Typical Cause and Action |
| --- | --- | --- |
| `169.254.169.254` timeout | VM → IMDS | Running outside a VM, proxy, misconfigured route/primary NIC, timeout, or IMDS outage |
| IMDS returns 400 | IMDS request | Missing `Metadata: true`, missing `api-version`/`resource`, or malformed query |
| IMDS token returns identity error | Azure identity | Identity not enabled, multiple user-assigned identities without selection, or identity detached from VM |
| IMDS returns 410/429/5xx | IMDS | Transient unavailability or rate limit; retry with bounded backoff |
| Vault `auth/azure/login` returns 400/403 | Vault auth method | Wrong Vault role, path, JWT/tenant/audience, or expired token; inspect redacted audit logs |
| Vault reports VM/resource group mismatch | Vault role and metadata | Mismatched `bound_*`, `vm_name`/`vmss_name`, or metadata vs. claims; compare with actual VM details |
| Vault cannot verify Azure resource | Vault → ARM | Vault's auth plugin credential lacks Azure resource read permission, wrong tenant/subscription, or ARM outage |
| Login succeeds but KV read returns 403 | Vault ACL policies | Role policy lacks `read` on `secret/data/orders`, KV v1/v2 mismatch, or wrong mount path |
| Works on VM A, fails on VM B | Per-VM identity/metadata | VM B uses a different identity, different metadata, overly tight role bindings, or different VMSS config |

Track three request groups separately: **IMDS/token**, **Vault auth login**, and **Vault secret API**. An invalid Azure token fails at login; an unprivileged Vault token fails at KV/Transit/PKI APIs. Do not assume every 403 means you need a new Azure token.

### Useful Monitoring Signals

- Call rate/latency to IMDS instance and identity token endpoints; IMDS 400/410/429/5xx error counts.
- Vault Azure login success/failure counts by role and workload source.
- Vault token renewal counts, renewal failures, near-expiry TTLs, and re-login counts.
- Vault API `permission denied` counts by endpoint (never put tokens/secrets in labels).
- Sanitized Vault audit logs and Azure Activity/diagnostic logs; include trace IDs/correlation IDs if available.

## 11. Practice and Integration Testing

### Exercise A — Prove Metadata and JWT Come from Different Sources

1. On a **test Azure VM**, enable a managed identity and call `/metadata/instance` to verify subscription, resource group, and VM name.
2. Call `/metadata/identity/oauth2/token` with Vault's configured audience; **inspect only `token_type`, `resource`, and `expires_on`** without printing `access_token`.
3. Create or read the VM's Vault Azure role; verify service principal, subscription, and resource group bindings.
4. Run a Spring Vault app configured with `AzureMsiAuthentication`, observing one login and subsequent KV reads.
5. Confirm from security logs that KV API calls use the **Vault token**, not the Azure JWT.

**Expected outcome:** distinguish VM identity, metadata, and both tokens by purpose. The number of KV reads does not equal the number of Vault logins.

### Exercise B — Testing Binding Failures

Operate only on test roles/VMs:

1. With the role binding the right identity and metadata: login succeeds.
2. Change the test role's service principal binding to a mismatched object ID: login fails.
3. Restore the identity binding but set an incorrect test resource group: observe verification or role mismatch errors depending on configuration.
4. Restore the role and remove `read` permission on the KV path: login can still succeed, while KV read returns 403.
5. Restore test policy/role and confirm the system recovers.

**Expected outcome:** distinguish three error classes: **identity proof**, **role binding**, and **Vault ACL policy**.

### Exercise C — Session Lifecycle and Resilience

1. Have the app call `VaultTemplate` multiple times using the same session manager; count logins in Vault audit logs.
2. Use a test role with an appropriate TTL and observe renewal or re-login per configuration; never revoke production tokens.
3. Restart the process on the VM to observe fresh session acquisition.
4. Simulate temporary Vault unreachability; measure timeouts/retries and application error reporting.
5. Simulate IMDS rate limits or unavailable metadata using mock clients/test doubles in CI.

**Expected outcome:** identify timeouts, Vault auth errors, permission errors, and token lifecycle errors from concrete signals.

### Exercise D — Unit/Integration Testing Without Real Azure

Separate responsibilities for testing:

| Mocked Component | Key Verifications |
| --- | --- |
| Fake IMDS instance endpoint | Valid `subscriptionId`, `resourceGroupName`, `name`, missing JSON fields, timeouts |
| Fake IMDS identity endpoint | Well-formed token response, 400/429/5xx errors, missing identity, multi-identity selection |
| Fake Vault Azure auth endpoint | Body has `role`, `jwt`, matching metadata; returns simulated Vault token with policy/TTL |
| Fake Vault KV endpoint | `VaultTemplate` attaches valid Vault token, distinguishes 403 vs. 404, leaks no secrets |
| Integration test on Azure VM sandbox | Verifies signature/audience/claims and role bindings against real Vault in an isolated environment |

Note: fake IMDS only verifies HTTP/metadata/client logic and **cannot replace** validating real JWT signatures, Azure RBAC, and Vault auth. Never treat dummy tokens in production tests as valid Azure identities.

## 12. Pre-Production Checklist

- [ ] VM/VMSS has the right managed identity attached; identity has clear lifecycle and ownership.
- [ ] Java calls IMDS properly, bypasses proxies, uses bounded timeouts/retries, and does not expose IMDS as an SSRF vector.
- [ ] Azure tokens request the right **resource/audience**, tenant, and target identity.
- [ ] Vault Azure auth mount, tenant, and Vault role match the Azure identity/metadata.
- [ ] Vault auth plugin holds required Azure API permissions; application holds minimal Azure permissions.
- [ ] Vault role grants **least-privilege Vault policies** for allowed KV, Transit, PKI, and paths.
- [ ] Vault token TTL/renew/re-login and restart/revocation scenarios are handled.
- [ ] Security metrics/auditing are active, without logging Azure JWTs, Vault tokens, or secrets.
- [ ] Integration tests cover happy paths plus at least role mismatch, policy denied, and IMDS failure cases.
- [ ] User-assigned identity selection is verified if a VM carries multiple identities; no reliance on unsupported builder parameters.

## 13. Self-Assessment Questions

1. Why does reading `/metadata/instance` successfully not prove a VM is authorized to log in to HashiCorp Vault?
2. When does `AzureMsiAuthentication` use the Azure JWT versus the Vault token?
3. How do `subscriptionId`, `resourceGroupName`, and `name` metadata differ from signed claims in the access token?
4. When a VM has multiple user-assigned identities, does the default Spring Vault builder provide `clientId(...)`? What extra checks or design are needed?
5. Why are the Vault Azure auth plugin's credential and the application VM's managed identity two separate identities?
6. If Vault login succeeds yet KV returns 403, should you check Azure RBAC or Vault policies first?
7. Why does Azure token expiration not immediately fail every in-flight KV request using an active Vault token?
8. When running in VMSS, what should you watch out for with `vmss_name` and `vm_name` in metadata/role bindings?
9. Which failures should be simulated when integration-testing Spring Vault and IMDS in CI?
10. When should `AzureVmEnvironment` be configured manually, and why can that configuration not spoof a managed identity?

## 14. Summary and References

The Azure VM authentication model connects **Azure-managed workload identities** with **policy-controlled HashiCorp Vault access**. IMDS supplies metadata and access tokens; Vault's Azure auth method verifies identity and issues Vault tokens; Spring Vault manages sessions and provides tokens to `VaultTemplate`. Each stage has its own TTL, permission configuration, and failure modes.

Official references to check exact API details for your version:

- [Spring Vault — Authentication Methods, Azure (MSI)](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API — AzureMsiAuthentication](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AzureMsiAuthentication.html)
- [Spring Vault API — AzureMsiAuthenticationOptions Builder](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AzureMsiAuthenticationOptions.AzureMsiAuthenticationOptionsBuilder.html)
- [HashiCorp Vault — Azure auth method](https://developer.hashicorp.com/vault/docs/auth/azure)
- [HashiCorp Vault API — Azure role/config/login](https://developer.hashicorp.com/vault/api-docs/auth/azure)
- [Microsoft Learn — Azure Instance Metadata Service](https://learn.microsoft.com/en-us/azure/virtual-machines/instance-metadata-service)
- [Microsoft Learn — Request managed identity token from Azure VM](https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/how-to-use-vm-token)
