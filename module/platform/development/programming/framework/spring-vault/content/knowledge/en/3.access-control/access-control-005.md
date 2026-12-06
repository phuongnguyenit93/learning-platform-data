# Distinguishing Successful Authentication from Secret Read Authorization in Spring Vault

A Java application built with **Spring Vault** logs into **HashiCorp Vault** successfully using Kubernetes authentication or AppRole. In the logs, obtaining the token looks completely normal. Yet the moment it calls `VaultTemplate` to read database configuration, the application receives **`403 permission denied`**. This is not necessarily a login failure: **Vault verifies identity and checks secret-read permissions at two separate stages**.

In the **Access Control** chapter, this lesson focuses on answering three questions: *Has Vault accepted the workload identity? Does the workload's token have permission to perform the submitted request? Does the requested secret exist and remain available?* Separating these three questions clearly helps you design least-privilege ACL policies, operate token/lease lifecycles, use KV secrets safely, and diagnose errors from Java applications without broadening permissions arbitrarily. The same principles apply to Transit encryption and PKI APIs, even though those engines have their own endpoints and business rules.

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish **authentication**, **authorization**, and **secrets-engine request fulfillment**.
- Explain why logging in via Kubernetes/AppRole successfully does not automatically grant `read` on a KV secret.
- Identify **token effective policies**, `path`, and `capabilities` to inspect when `VaultTemplate` receives `403`.
- Read KV v2 ACL paths properly, distinguishing `data/` from `metadata/` and `list`.
- Design tests proving the right workload can read its own secret while being unable to read another workload's secret.
- Separate unauthorized access errors from missing secrets, deleted versions, or expired tokens.
- Structure error handling, system observability, and integration tests without exposing tokens or secret values.

## 2. A Request Must Pass Through Three Gates

Consider a workload `invoice-api` running in Kubernetes namespace `production`. It needs to read the secret with logical key `invoice-api/runtime` from KV v2 mounted at `secret/`.

```mermaid
flowchart TD
    A["Pod invoice-api: ServiceAccount JWT"] --> B["Kubernetes auth: login"]
    B --> C{"Identity/role valid?"}
    C -->|No| D["Login failed"]
    C -->|Yes| E["Vault issues token"]
    E --> F["Spring Vault: GET /v1/secret/data/invoice-api/runtime"]
    F --> G{"Token and ACL allow read?"}
    G -->|No| H["403 permission denied"]
    G -->|Yes| I{"KV v2 has readable version?"}
    I -->|No| J["Not found / version unavailable"]
    I -->|Yes| K["Vault returns secret value"]
```

Each "gate" means something different:

| Stage | What does Vault check? | What does success prove? |
| --- | --- | --- |
| **1. Authentication** | Workload presents a JWT, RoleID/SecretID, or credentials matching the auth method and role | Identity/credentials accepted; Vault can issue a token |
| **2. Authorization** | Token is still valid and holds the required capability on the **actual API path**, considering effective policies | Request is permitted to proceed to the secrets engine |
| **3. Backend validation** | Key, version, payload, and KV/Transit/PKI rules are valid | Operation executes and returns a result if backend data/conditions match |

A successful login **only confirms gate 1**. It does not prove gate 2 or gate 3 will succeed. Likewise, a request passing ACL checks can still fail because the key does not exist, a KV version was deleted, a write payload fails CAS, or a certificate request violates a PKI role.

> **Key takeaway:** The auth method answers *"Who are you?"*. The ACL policy answers *"What operations can this token perform on which API path?"*. The secrets engine answers *"Are the resource and business request valid to process?"*.

## 3. What Does Successful Authentication Actually Mean?

### 3.1. Kubernetes Authentication

In the common model, a Pod carries a Kubernetes-issued ServiceAccount token. Spring Vault or the associated configuration component submits this token to Vault's Kubernetes auth endpoint, such as `auth/kubernetes/login`. Vault verifies identity against the auth method and role configuration, for example:

- ServiceAccount must be `invoice-api`.
- Pod must reside in namespace `production`.
- JWT must be valid and satisfy constraints such as audience when configured.
- The selected Vault role must exist and allow that identity.

Illustrative **administrative** command, assuming Kubernetes auth is configured at `auth/kubernetes/`:

```bash
# Example in a test environment; requires permission to configure auth roles.
vault write auth/kubernetes/role/invoice-api \
  bound_service_account_names=invoice-api \
  bound_service_account_namespaces=production \
  token_policies=invoice-api-runtime \
  token_ttl=30m
```

This command illustrates mapping a Kubernetes workload to policy `invoice-api-runtime`. Having a role with that name **does not guarantee** policy `invoice-api-runtime` contains the right `read` rule; the policy is an independent configuration that must be created, reviewed, and tested.

A successful login gives the workload a Vault token. The application then uses that **Vault token** to call KV/Transit/PKI. The Kubernetes ServiceAccount token serves as proof for the login step; it does not replace the Vault ACL token across requests.

### 3.2. AppRole Authentication

A batch job or service running outside Kubernetes can use AppRole. With AppRole, a valid combination of RoleID and SecretID lets the workload log in. Upon success, Vault likewise issues a token bound to the role's policies.

Illustrative scenarios:

| Auth method | Authentication input | Result when valid | What is NOT yet guaranteed |
| --- | --- | --- | --- |
| Kubernetes | ServiceAccount JWT, Vault role | Vault token | Permission to read `secret/data/invoice-api/runtime` |
| AppRole | RoleID, SecretID, Vault role | Vault token | Permission to read `secret/data/invoice-api/runtime` |
| Userpass/OIDC (if used) | Credentials per the respective method | Vault token | Permission to run each business API call |

Auth methods have their own constraints and security properties, yet once login succeeds, **ACL rules still govern every request using the token**. Never use administrator credentials or a root token as a "workaround" for secret-read errors in an application.

### 3.3. A Login Response Only Speaks About Identity and Token

Illustrative response **abbreviated with sensitive data redacted**:

```json
{
  "auth": {
    "client_token": "<redacted>",
    "accessor": "<redacted>",
    "policies": ["default", "invoice-api-runtime"],
    "lease_duration": 1800,
    "renewable": true
  }
}
```

This is an **illustrative** structure, not a usable token. The `auth.policies` field gives partial information about policies attached to the token, but cannot by itself confirm the token may read a secret. To know, you must inspect **ACL contents**, effective policies, and the specific API path. Some Vault Identity setups also include **identity policies** alongside token policies; never look only at one policy array in the login response and treat it as the entire authorization picture.

The TTL/renewable fields also describe the **token lifecycle**, not permission to read a key. A renewable 30-minute token is still denied when calling an unauthorized path.

## 4. Policies Are Where Read Permission Is Granted

Suppose the business requirement is: only `invoice-api` may read a secret containing its own configuration. A least-privilege policy:

```hcl
# invoice-api-runtime.hcl
# KV v2 mounted at "secret".
path "secret/data/invoice-api/runtime" {
  capabilities = ["read"]
}
```

An administrator loads the policy:

```bash
# Run with an identity permitted to manage ACL policies.
vault policy write invoice-api-runtime invoice-api-runtime.hcl
vault policy read invoice-api-runtime
```

Then the workload's auth role is linked to this policy. When `invoice-api` logs in and receives the appropriate token, it can call:

```text
GET /v1/secret/data/invoice-api/runtime
```

Two things must hold simultaneously:

1. The token used for the request carries an **effective policy** granting `read` at `secret/data/invoice-api/runtime`.
2. The client actually calls that exact endpoint and the token has neither expired nor been revoked.

The policy above **does not allow** writing secrets, listing all keys, reading `finance/payroll`, or destroying a KV version. That is the boundary to maintain at the workload level.

### 4.1. KV v2 Paths Must Match the Real API Path

A common mistake is writing the policy as:

```hcl
# ANTI-PATTERN: missing "data/" when KV is mounted as version 2.
path "secret/invoice-api/runtime" {
  capabilities = ["read"]
}
```

Meanwhile, Spring Vault sends the request to `secret/data/invoice-api/runtime`. The policy grants the key name *as the author intuitively imagined it*, yet **fails to match the actual API path**, resulting in denial.

If KV v2 is mounted at `app-secrets/` instead of `secret/`, the correct path is:

```hcl
path "app-secrets/data/invoice-api/runtime" {
  capabilities = ["read"]
}
```

There is no mandatory fixed mount name. Always verify the actual path and engine type in Vault, as well as the namespace/cluster the workload accesses.

### 4.2. Having `read` on `data/` Does Not Imply `list` on `metadata/`

KV v2 separates reading **values** from **metadata** operations:

| Operation | API path (without `/v1/`) | Capability |
| --- | --- | --- |
| Read secret value | `secret/data/invoice-api/runtime` | `read` |
| Read version history/settings | `secret/metadata/invoice-api/runtime` | `read` |
| List keys under `invoice-api` | `secret/metadata/invoice-api` | `list` |
| Write value to KV v2 | `secret/data/invoice-api/runtime` | `create` or `update` depending on operation |
| Soft-delete current version | `secret/data/invoice-api/runtime` via DELETE | `delete` |
| Permanently destroy specified versions | `secret/destroy/invoice-api/runtime` | `update` |

A service needing a fixed key **does not need** `list`, even if developers are used to "listing first, then reading". `list` can expose key names, so it must be reviewed separately. Do not grant `read` on metadata merely because GET data returns version metadata inline.

### 4.3. Multiple Policies Do Not Mean Every Permission Applies Equally

A token may carry multiple token policies and identity policies. Vault evaluates effective permissions using ACL rules, including `path` pattern matching and `deny` handling. Therefore:

- Policy `invoice-api-runtime` granting `read` on one key **does not unlock** other keys.
- A second policy may add permissions at a path if combination rules allow.
- An effective `deny` rule can reject a request even if an operator thought another policy granted access.
- Wildcards like `secret/data/*` or `secret/*` have different scopes; never infer permissions from a policy name alone.

To diagnose with certainty, evaluate **effective capabilities at the specific path** using the appropriate token/identity, while reviewing roles, actual policies, mount, and namespace.

## 5. Spring Vault Example: Login Succeeds, Yet `get()` Fails

Spring Vault is typically configured with an appropriate `ClientAuthentication` and session manager to acquire and hold tokens. When code calls `VaultTemplate`, requests are sent with the token supplied by the session. If permissions are lacking, **the SDK cannot request extra policies on its own**.

Example service reading a single config:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class InvoiceConfigService {

    private final VaultKeyValueOperations kv;

    public InvoiceConfigService(VaultTemplate vaultTemplate) {
        // "secret" is the KV v2 mount.
        this.kv = vaultTemplate.opsForKeyValue(
                "secret",
                KeyValueBackend.KV_2);
    }

    public Map<String, Object> loadRuntime() {
        // "invoice-api/runtime" is the key relative to the mount.
        VaultResponse response = kv.get("invoice-api/runtime");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Secret invoice-api/runtime does not exist or has no data");
        }

        return response.getData();
    }
}
```

The `get(...)` call above maps to:

```text
GET /v1/secret/data/invoice-api/runtime
ACL: read at secret/data/invoice-api/runtime
```

If the token lacks permission, Spring Vault typically throws an exception for the failed request, such as a Vault exception wrapping a `403` response. This is **different** from `kv.get()` returning `null` or missing data, so never write code treating **all read errors** as "secret does not exist".

### 5.1. Do Not Call Low-Level `VaultTemplate` Without `data/`

The two call styles take different paths:

```java
// KV v2 API: pass the logical key, library maps "data/" automatically.
vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2)
             .get("invoice-api/runtime");

// Lower-level API: specify the full endpoint already including "data/".
vaultTemplate.read("secret/data/invoice-api/runtime");
```

Anti-pattern:

```java
// Wrong: KV_2 is already selected, yet data/ is embedded in the logical key.
vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2)
             .get("data/invoice-api/runtime");
```

Never add policies to accommodate an API path misconstructed in code. Fix the path sent by the client first.

### 5.2. Error Handling That Distinguishes "Not Found" from "Unauthorized"

The following snippet clarifies how to preserve Vault error information at the service layer. It illustrates only the handling boundary; exact exceptions/HTTP status mapping depend on the Spring Vault version and setup:

```java
import java.util.Map;

import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.support.VaultResponse;

public class RequiredSecretLoader {

    private final VaultKeyValueOperations kv;

    public RequiredSecretLoader(VaultKeyValueOperations kv) {
        this.kv = kv;
    }

    public Map<String, Object> requireSecret(String logicalKey) {
        try {
            VaultResponse response = kv.get(logicalKey);
            if (response == null || response.getData() == null) {
                throw new IllegalStateException(
                        "Required secret does not exist or has no data");
            }
            return response.getData();
        } catch (VaultException ex) {
            // Do not print tokens, credentials, or sensitive response bodies.
            // Prevent Vault exceptions from turning into fake missing-data errors.
            throw new IllegalStateException(
                    "Unable to read secret from Vault; check permissions and backend",
                    ex);
        }
    }
}
```

In production, the error handler should inspect **structured status codes** from the underlying client to classify `401/403`, `404`, `400`, and network failures, rather than substring-matching exception messages. When returning errors to public APIs, never forward raw tokens, internal policies, or secret contents to end users.

### 5.3. Application Startup and Secret Fetching Timing

If Spring Cloud Vault or Spring Boot configuration integration loads secrets automatically at **startup**, a `403` error may occur before controllers are created. The paths Spring Cloud Vault constructs from backend/context/profile may differ from manual `VaultTemplate` calls. Verify the actual configuration of the mechanism in use, such as:

- Backend/mount configured for the environment.
- Application/context name and profiles composed into logical keys.
- KV backend version (v1 or v2).
- Which auth method acquired the token/session.

A workload logging in successfully does not guarantee every **property source** Spring Cloud Vault tries to load is included in the token's policies. If the application genuinely needs multiple contexts, list **every endpoint it calls** and intentionally grant permissions for each.

## 6. Concrete Scenario: "Login OK, Reading Secret Returns `403`"

Suppose application logs show Kubernetes login succeeded, and immediately afterward KV GET is denied. Do not stop at "login worked, so Vault is broken". Evaluate independent hypotheses:

| Hypothesis | Evidence to look for | Correct action |
| --- | --- | --- |
| Auth role assigns **wrong policy** | Token/role lacks `invoice-api-runtime` | Fix workload → role/policy mapping after review |
| Policy exists but **lacks `read`** | HCL only has `list`, `create`, or `update` | Grant `read` on the exact data path if required by business logic |
| Policy has wrong **KV v2 path** | Has `secret/invoice-api/runtime`, missing `data/` | Fix ACL to `secret/data/invoice-api/runtime` |
| Wrong **mount** | Java calls `kv-prod/` while HCL says `secret/` | Cross-check actual mount and align client/policy |
| Wrong **namespace/cluster** | Service points to a Vault namespace/cluster different from where policy is configured | Check workload endpoint and namespace |
| Received token of **another role** | Pod runs under an unexpected ServiceAccount or an AppRole from another environment | Identify exact identity/auth mount/role in use |
| Additional policy with **effective `deny`** | Combined permissions differ from a single HCL file | Check effective ACLs and path precedence rules |
| Token no longer valid at KV call time | Token expired/revoked between login and request | Check TTL, session renewal, and re-login mechanism |
| Path-building bug in Java | Passed `data/invoice-api/runtime` into `get()` with `KV_2` | Fix logical key; never grant ACL for the buggy path |

**Do not confuse `403` with `404`.** After ACLs allow access, an uncreated secret or a soft-deleted version may return "not found"/unavailable. Actual HTTP status codes also depend on endpoint, Vault version, environment, and client layer; when diagnosing, combine request path, status code, audit records, and backend state.

### Another Example: Login OK, `get()` Works, Yet `list()` Fails

Policy:

```hcl
path "secret/data/invoice-api/runtime" {
  capabilities = ["read"]
}
```

Result:

| Request | Expected |
| --- | --- |
| `GET secret/data/invoice-api/runtime` | Succeeds if key exists |
| `LIST secret/metadata/invoice-api` | Denied |
| `GET secret/data/payroll-api/runtime` | Denied |
| `POST secret/data/invoice-api/runtime` | Denied |

`list()` being denied **does not prove login failed**, nor is it necessarily a bug. It is the expected outcome of least privilege when the service only needs one known key.

## 7. Verifying Effective Policies with the Actual Workload Token

To distinguish login failures, policy mistakes, and data issues, testing must use **the workload's exact identity**. Never use a root token to conclude the service has proper permissions.

### 7.1. Confirm the Exact Path to Test

With KV v2 mount `secret/`, the CLI accepts the *logical key*:

```bash
# CLI automatically maps to the KV v2 data/ API.
vault kv get -mount=secret invoice-api/runtime
```

However, capability checks must specify the **API path**:

```bash
# Run with the test workload token.
vault token capabilities secret/data/invoice-api/runtime

# Paths expected to be unauthorized:
vault token capabilities secret/data/payroll-api/runtime
vault token capabilities secret/metadata/invoice-api
vault token capabilities secret/destroy/invoice-api/runtime
```

With a single-key read policy, expected output is `read` for the first line and `deny` for the remaining three. If capabilities are broader, check what other policies the token carries. If the capability-check tool itself is denied because the token lacks self-inspection permission (for example when the `default` policy is omitted), use a diagnostic method approved by administrators.

### 7.2. Inspecting Token Details Without Exposing Secrets

If the token is permitted self-lookup, inspect TTL/policies via:

```bash
# Run CLI with test token; do not print the token to screen.
vault token lookup
```

Only inspect necessary details such as policy names, TTL, renewable status, and entity/role when allowed. This is diagnostic information, **not sufficient proof** that a specific path can be read. If the auth method attaches identity policies, factor them in when evaluating effective permissions.

In environments with audit logs, operations can correlate **login timestamps** with **denied GET requests** via appropriate audit fields to verify whether they truly come from the same workload/token. Never log raw tokens, SecretIDs, or secret details inside application logs just for correlation.

### 7.3. Testing Real Requests

`vault token capabilities` verifies expected ACLs, yet does not prove readable data exists. Also verify:

1. The KV v2 mount and key are provisioned in the test environment.
2. The workload token actually reads the allowed key.
3. The token is denied on unnecessary keys/operations.
4. Spring Vault parses the response structure and handles errors properly.
5. No path is widened by extra policies or unintended wildcards.

A request failing because a key does not exist cannot substitute for an **ACL-must-deny** test. For important negative tests, provision a valid resource first, then test with the under-privileged token to confirm denial.

## 8. Hands-On: Two Workloads Both Log In Successfully, Yet Have Different Read Rights

Set up a **dedicated integration Vault environment** (or test instance) with KV v2 mount `secret/` and dummy keys:

```text
secret/data/invoice-api/runtime
secret/data/payroll-api/runtime
```

Create two ACL policies. First, for workload `invoice-api`:

```hcl
# invoice-api-runtime.hcl
path "secret/data/invoice-api/runtime" {
  capabilities = ["read"]
}
```

Second, for workload `payroll-api`:

```hcl
# payroll-api-runtime.hcl
path "secret/data/payroll-api/runtime" {
  capabilities = ["read"]
}
```

Operations configures two matching auth roles; each binds the identity and attaches only that workload's policy. For instance, with Kubernetes authentication, role `invoice-api` binds ServiceAccount `invoice-api`, while role `payroll-api` binds ServiceAccount `payroll-api`. Both workloads authenticate successfully, yet their read permissions differ:

| Check | `invoice-api` token | `payroll-api` token |
| --- | --- | --- |
| Auth method login | Succeeds | Succeeds |
| GET `secret/data/invoice-api/runtime` | Allowed | Denied |
| GET `secret/data/payroll-api/runtime` | Denied | Allowed |
| LIST `secret/metadata/invoice-api` | Denied | Denied |
| POST update `secret/data/invoice-api/runtime` | Denied | Denied |
| DELETE `secret/data/invoice-api/runtime` | Denied | Denied |

This is practical proof of the distinction: **authentication succeeds for both**, yet secret read requests are decided **afterward** by each token's policies.

### Extending to Spring Vault Integration Tests

In Java integration tests, initialize two clients/sessions with independent identities. The test can be expressed with assertions like (pseudocode):

```java
// Pseudocode: each client logs in as its own workload in test Vault.
assertDoesNotThrow(() ->
    invoiceClient.opsForKeyValue("secret", KV_2)
                 .get("invoice-api/runtime"));

assertThrows(VaultException.class, () ->
    invoiceClient.opsForKeyValue("secret", KV_2)
                 .get("payroll-api/runtime"));

assertDoesNotThrow(() ->
    payrollClient.opsForKeyValue("secret", KV_2)
                 .get("payroll-api/runtime"));
```

`invoiceClient`, `payrollClient`, and `KV_2` are illustrative placeholders, not a complete test class. In real tests, verify the **denied HTTP status**, provision the target key beforehand, and ensure no extra policy grants broad permissions; `assertThrows` alone is insufficient since failures could stem from networking or missing secrets.

If the workload uses Spring Cloud Vault to load secrets at startup, add an integration test verifying that context/backend/profile resolve to the **exact KV v2 API path**, and that application startup fails cleanly when a required secret is absent.

## 9. Token TTL, Leases, and Read Permissions Are Independent Axes

Some incidents only surface after an application has been running smoothly:

- At 09:00, login succeeds and the token has `read` on the right path.
- At 09:10, KV reads succeed.
- Once the token expires or is revoked, subsequent requests fail **even though the HCL policy never changed**.
- If the session manager does not renew or re-login properly, the application may keep sending an invalid token.

Separate these mechanisms:

| Aspect | What does it control? | Automatically grants KV read? |
| --- | --- | --- |
| **Auth method + role** | Who can log in and which token/policies are issued | No; read permission must be in a policy |
| **Token TTL, max TTL, renewable** | How long the token stays valid and how it renews | No |
| **KV v2 ACL policy** | Whether `read` is allowed on `data/<key>` | Yes, for matching path/operation |
| **KV version state** | Whether the version exists, is soft-deleted, or destroyed | No; determines whether data is readable after ACL |
| **Dynamic-secret lease** | Lifetime of dynamic credentials and renew/revoke mechanics | No; distinct from token TTL and KV versions |

`update` on `auth/token/renew-self` (when needed and granted) only permits calling one's own token-renewal endpoint. Vault still enforces renewable flags, max TTL, and auth role limits. **A successful renewal never adds `read` capability** to a previously forbidden KV path.

Similarly, Transit encryption uses endpoints like `transit/encrypt/invoice-pii`, and PKI issuance uses endpoints like `pki_int/issue/invoice-client` (with matching mount names), typically requiring `update` on the exact endpoint. Successful login does not pre-grant those either. Transit key and PKI role constraints are checked separately after ACLs.

## 10. Diagnosing from Observable Signals

To reduce troubleshooting time, track **authentication** and **authorization** as two distinct event groups, correlating request IDs/timestamps in line with organizational security policy.

| Signal | Questions to answer | Example action |
| --- | --- | --- |
| Login failed | Is JWT/RoleID/SecretID valid? Are auth role and auth mount right? | Check role binding, JWT audience, auth config |
| Login succeeded, KV GET `403` | Which policies does the token carry? Is the API path right? Is `read` granted? | Inspect `secret/data/...`, effective policies |
| Login succeeded, KV GET returns no data | Does the key exist? Is the version soft-deleted/destroyed? KV v1 or KV v2? | Verify backend, version state, key |
| Login succeeded, GET data works, LIST `403` | Does the workload actually need `list` on `metadata/`? | Keep denied or grant narrowly after review |
| Reads work initially, fail later | Did token reach TTL, get revoked, or fail session renewal? | Inspect token lifecycle, renew/re-login |
| Fails only in production | Do mount, namespace, auth role, or Vault cluster differ from staging? | Compare deployment config and permissions in that exact environment |

For logging/monitoring:

- Record **operation type**, outcome, latency, and error code per workload; redact paths if secret names are sensitive.
- Combine Vault audit logs with application telemetry to distinguish successful login from denied GET calls.
- Never log `client_token`, SecretIDs, JWTs, passwords, sensitive ciphertexts, private keys, or secret values.
- Monitor abnormal `403` spikes, failed logins, renew/re-login failures, and Vault latency changes.
- Never retry `403` permission errors infinitely; retrying does not change policies. Only retry transient errors with bounded backoff/circuit breakers appropriate to the error type.

## 11. Practice Exercises

### Exercise 1 — Login Succeeds, Policy Misses Endpoint

Service `checkout-api` logs in via AppRole successfully. Current policy:

```hcl
path "config/checkout-api/payment" {
  capabilities = ["read"]
}
```

Meanwhile, the KV **v2** mount is `config/`, and the code calls:

```java
vaultTemplate.opsForKeyValue("config", KeyValueBackend.KV_2)
             .get("checkout-api/payment");
```

Why can this return `403`, and what must be fixed?

<details>
<summary>Suggested answer</summary>

Login only proves the AppRole is valid. Spring Vault with `KV_2` calls `GET /v1/config/data/checkout-api/payment`. The policy is missing `data/`. Fix the ACL to:

```hcl
path "config/data/checkout-api/payment" {
  capabilities = ["read"]
}
```

Then confirm the role's token actually receives this policy and the key exists in the test environment.

</details>

### Exercise 2 — Both Workloads Log In Successfully

Token A has `read` on `secret/data/team-a/runtime`; Token B has `read` on `secret/data/team-b/runtime`. Both log in successfully. Can Token A read `team-b/runtime`?

<details>
<summary>Suggested answer</summary>

No, unless Token A carries another policy granting that permission. Successful login does not expand permissions beyond effective ACLs. Test with Token A: reading `team-a/runtime` succeeds; reading `team-b/runtime` is denied.

</details>

### Exercise 3 — Has `read` on Data, Yet `list` Is Denied

A service has `read` on `secret/data/worker/runtime` but cannot run `vault kv list -mount=secret worker`. What should be changed?

<details>
<summary>Suggested answer</summary>

If the service only needs to read a fixed key, change nothing: listing keys is a separate permission requiring `list` on `secret/metadata/worker`. Only add it if the application genuinely has a listing use case and key-name exposure has been reviewed.

</details>

### Exercise 4 — GET Returns No Data

After adding the exact `read` policy, a GET request returns no value. Can you conclude this is still an authorization error?

<details>
<summary>Suggested answer</summary>

Not yet. Check the actual HTTP status/exception, key/mount, KV v2 version state, namespace, and token. A non-existent key or deleted version cannot be read even with the right ACL. Separate permission to call an endpoint from whether data exists.

</details>

### Exercise 5 — Read Permissions After Token Renewal

A service holds a renewable token, yet its ACL lacks `read` on `secret/data/orders/runtime`. Will renewing the token resolve `403` on that path?

<details>
<summary>Suggested answer</summary>

No. Renewal only affects token lifetime within Vault's limits. To read the secret, the token still needs a policy granting `read` on the matching API path. Do not conflate token TTL mechanics with KV authorization.

</details>

## 12. Checklist Before Concluding "Vault Login Worked, So Permissions Are Fine"

1. **Authentication:** is there evidence the auth method accepted the right workload identity, right role, and issued a valid token?
2. **Token:** is the GET request using the exact newly issued token/session, neither expired nor revoked?
3. **Effective policies:** does the token hold all expected policies; is any other policy or `deny` changing the outcome?
4. **Mount and namespace:** is the service calling the right Vault cluster/namespace and actual KV v2 mount?
5. **API path:** with `VaultKeyValueOperations(KV_2)`, is the actual HTTP path `<mount>/data/<logical-key>`, not just the key name?
6. **Capability:** does that path actually grant `read`, rather than `list` or `update`?
7. **Backend state:** does the key/version exist without being soft-deleted/destroyed, and does the response match expected structure?
8. **Bidirectional testing:** can the workload read its own key while being denied out-of-scope keys and unnecessary write/delete/list operations?
9. **Lifecycle:** can the session renew/re-login when needed; are token TTL and dynamic-secret leases managed by their proper mechanisms?
10. **Monitoring:** does telemetry/audit clearly distinguish login errors, ACL `403`, and backend `404` without exposing credentials?

**Lesson takeaway:** **Successful Vault login is a necessary prerequisite for a token to call APIs, not proof the token is authorized to read a secret.** Read permission must be granted via an ACL matching **the right workload, right mount, right KV v2 path, and `read` capability**. By verifying authentication, authorization, and secret state separately, Spring Vault applications handle errors accurately, preserve least privilege, and operate more reliably.
