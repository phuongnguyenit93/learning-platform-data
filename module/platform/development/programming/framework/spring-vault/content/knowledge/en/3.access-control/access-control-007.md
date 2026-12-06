# Application Tokens vs. Administrative Tokens in Spring Vault

A Java application using **Spring Vault** to connect to **HashiCorp Vault** normally only needs to read a few KV secrets, run Transit encryption operations, or request certificates from an approved PKI role. Meanwhile, Vault operators need to manage auth methods, ACL policies, secrets engines, and incident response. If both share a single Vault token with administrative privileges, a bug in the application can open the door to modifying authorization policies, issuing unauthorized tokens, or altering secrets engine configurations.

The topic **"Application Tokens vs. Administrative Tokens"** belongs to the **Access Control** chapter. This lesson clarifies that these two token categories differ primarily in **identity, issuance source, policies, scope, and lifecycle**, rather than Vault having a technical token type labeled "application" or "administrator". We will connect this with `VaultTemplate`, workload authentication, KV v2, token and lease lifecycles, Transit encryption, PKI, monitoring, and integration testing.

## 1. Learning Outcomes

After this lesson, you can:

- Distinguish **application tokens**, **administrative tokens**, **root tokens**, and technical token types such as *service tokens* or *batch tokens*.
- Design application tokens with ACLs allowing only genuinely needed business endpoints, such as `secret/data/orders-api/runtime`.
- Explain why simply having a valid login token or a policy named `admin` is insufficient to conclude a request is allowed.
- Choose workload authentication methods such as Kubernetes auth or AppRole instead of embedding static administrative tokens in source code.
- Distinguish token TTL/renewal, token revocation, and dynamic secret leases; know when re-login is required.
- Verify effective permissions using separate application and administrative tokens, including requests that **must be denied**.
- Interpret and handle `403`/`404`, expired-token errors, and monitoring signals without leaking credentials.

## 2. "Application Token" and "Administrative Token" Are Purpose-Based Classifications

A Vault token is the credential used to send requests to Vault. Every token has an effective policy set and lifecycle attributes. The labels "application token" or "administrative token" describe **who uses the token, what it is used for, and what permissions it holds**.

| Criterion | Application token | Administrative token |
| --- | --- | --- |
| Subject | Java service, batch job, sidecar, or automated workload | Authorized Vault operator or administrative workflow |
| Issuance source | Workload identity login via Kubernetes, AppRole, JWT/OIDC, or matching method | Operator identity login or controlled token-issuance workflow |
| Policy | Only business APIs, e.g., reading one KV key or calling Transit encrypt | Only assigned administrative endpoints, e.g., configuring one auth role or policy |
| Lifetime | Bounded TTL, automatic renewal/re-login where allowed | TTL and session duration fit for admin tasks; limit long-lived privileged sessions |
| Storage | Held via application session management, never committed to Git or logged | Held in controlled admin sessions/tools; never placed in runtime configs |
| Potential blast radius | Read secrets or use engines within policy bounds | Can alter permissions or configurations of other workloads |
| Testing | Business requests succeed; admin requests and out-of-scope access fail | Assigned admin tasks succeed; out-of-scope endpoints are denied |

**An administrative token is not necessarily a root token.** Operations teams can use tokens restricted to editing only one configuration subset. Conversely, a service token might accidentally be granted overly broad policies; therefore **never judge privilege levels by a token's name or type**.

```mermaid
flowchart TB
    A["Java orders-api: workload identity"] --> B["Vault auth method"]
    B --> C["Application token"]
    C --> D{"Vault ACL"}
    D -->|"read: KV data"| E["KV v2"]
    D -->|"update: Transit encrypt"| F["Transit"]
    D -->|"No admin rights"| G["403"]
    H["Operator: admin identity"] --> I["Vault auth method / admin session"]
    I --> J["Scoped admin token"]
    J --> K{"Vault ACL"}
    K -->|"Manage assigned policy/role"| L["Vault configuration"]
    K -->|"Out of assigned scope"| M["403"]
```

A workload can log in successfully and still be denied when reading a secret; an administrator can log in successfully yet lack permission to modify all mounts. **Authentication** verifies identity, whereas **authorization** checks every API path and capability on the token.

## 3. Do Not Confuse Token Purpose with Vault Token Types

Vault distinguishes technical token types; the two commonly discussed are **service tokens** and **batch tokens**. In addition, tokens carrying the **root policy** hold supreme privileges. These concepts do not map one-to-one onto "application" and "administrative".

| Concept | Meaning | What to remember |
| --- | --- | --- |
| **Service token** | Stateful token managed by Vault, supporting features like lookup by accessor, token hierarchy, or renewal depending on config | Can be used for applications **or** admin tasks; permissions come from policies |
| **Batch token** | Lightweight token suited to certain high-scale workloads; has specific limitations around management, renewal, and lifecycle | Not automatically the "safest application token"; check auth method capabilities and app requirements |
| **Token with application policies** | Token holding restricted business permissions | May be a service token or another suitable type depending on config |
| **Token with administrative policies** | Token with permissions on configuration/management endpoints | Should still be scoped in paths, duration, and identity |
| **Root token / token with root policy** | Supreme privilege capable of bypassing normal ACL checks | Reserved for controlled emergency/initialization operations; **never** put in Java runtime |

Attributes such as **TTL, renewable, policies, token type, parent/child, orphan, and accessor** are independent dimensions to verify according to how the token is created. Never assume that:

- A token used by an application definitely cannot create other tokens.
- A service token is always renewable.
- A batch token always fits every session manager.
- A token carrying a policy named `admin` is definitely root.
- A token whose raw value stays out of logs is already safe if shared across multiple workloads.

### What Is a Root Token's Role?

Root tokens are designed for a few ultra-privileged tasks, such as initialization or administrative recovery. They represent a high-impact target if leaked. A safe operational workflow uses them only for the necessary window, then **revokes or safeguards them under the organization's privileged-access procedures**; day-to-day operations should use operator identities with narrower policies.

Putting a root token into `application.yml` or a static environment variable across services is not a fix for `403` errors. It defeats workload-level authorization and eliminates blast-radius containment if a service is compromised.

## 4. Application Tokens: Scoped to Exact Workload and Function

Suppose `orders-api` is a Spring Boot service with three requirements:

1. Read configuration `orders-api/runtime` from KV v2 mount `app-kv/`.
2. Encrypt data with Transit key `orders-pii` at mount `crypto/`.
3. Have no secret-listing, secret-writing, or Vault-administration capabilities.

Appropriate HCL policy:

```hcl
# orders-api-runtime.hcl
path "app-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}

path "crypto/encrypt/orders-pii" {
  capabilities = ["update"]
}
```

For a token carrying only this policy (aside from separately granted self-service permissions, if any):

| Request | Expected |
| --- | --- |
| GET `app-kv/data/orders-api/runtime` | Allowed: `read` |
| POST `crypto/encrypt/orders-pii` | Allowed: `update` |
| GET `app-kv/data/payroll-api/runtime` | Denied |
| LIST `app-kv/metadata/orders-api` | Denied |
| POST `app-kv/data/orders-api/runtime` | Denied |
| POST `crypto/decrypt/orders-pii` | Denied if business logic does not need decryption |
| PUT/POST `auth/kubernetes/role/orders-api` | Denied |
| PUT/POST `sys/policies/acl/orders-api-runtime` | Denied |

Two points to clarify:

- **KV v2:** `VaultKeyValueOperations` accepts the logical key `orders-api/runtime`, while the actual read endpoint is `app-kv/data/orders-api/runtime`. Having `read` on `app-kv/orders-api/runtime` is insufficient.
- **Transit:** encryption typically uses POST at `crypto/encrypt/orders-pii` and requires `update`; no management rights on `crypto/keys/orders-pii` are needed. If the service only encrypts, never grant `decrypt`.

### 4.1. Issuance Source for Application Tokens

Use **workload-identity-bound authentication**, such as Kubernetes auth:

```text
Pod ServiceAccount JWT
       ↓
POST /v1/auth/kubernetes/login
       ↓
Vault verifies JWT and Kubernetes auth role bindings
       ↓
Short-lived token with orders-api-runtime policy
       ↓
Spring Vault uses token to call KV/Transit
```

An administrator can configure the Kubernetes auth role, for example:

```bash
# Administrative configuration example; never run with an application token.
# Assumes auth mount and Kubernetes connection are already configured.
vault write auth/kubernetes/role/orders-api \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=production \
  token_policies=orders-api-runtime \
  token_ttl=30m
```

The role binds **ServiceAccount and namespace** and defines the policies issued to the token. Succeeding at `auth/kubernetes/login` does not imply permission to read a secret if the ACL lacks the path/capability. In environments using **AppRole**, the idea is similar: the role defines token policies, while RoleID/SecretID are delivered over a secure channel for workload login.

**Never grant an application token permission to read or edit** `auth/kubernetes/role/orders-api`. That is the **auth role management** endpoint, not the service's login endpoint.

### 4.2. How Does Spring Vault Use Application Tokens?

Once `ClientAuthentication` and an appropriate session manager are configured, `VaultTemplate` uses the token supplied by authentication. Service code only specifies the **secret to read**:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersSecrets {

    private final VaultKeyValueOperations kv;

    public OrdersSecrets(VaultTemplate vaultTemplate) {
        // "app-kv" is the KV v2 mount.
        this.kv = vaultTemplate.opsForKeyValue(
                "app-kv", KeyValueBackend.KV_2);
    }

    public Map<String, Object> loadRuntimeConfig() {
        // Pass only the logical key; Spring Vault maps to data/.
        VaultResponse response = kv.get("orders-api/runtime");
        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Missing required config orders-api/runtime");
        }
        return response.getData();
    }
}
```

Actual request in this example:

```text
GET /v1/app-kv/data/orders-api/runtime
ACL: read on app-kv/data/orders-api/runtime
```

No `VaultTemplate` call "elevates privileges" for a token. If the token is denied, inspect identity, policies, and request path; never swap in a root token.

In systems using **Spring Cloud Vault** to load configuration at startup, also verify which API paths the configured backend/context/profiles generate. A workload allowed to read one key can hit `403` at startup if Spring Cloud Vault is configured to load multiple contexts; check **which keys are genuinely needed** before expanding policies.

## 5. Administrative Tokens: Also Need Least Privilege

Vault operators have varied responsibilities: managing one policy, updating an auth role, enabling/disabling secrets engines, managing PKI, auditing, and revoking tokens. Never share a single omnipotent token across all tasks by default.

Example operational roles in an organization:

| Task | Scope to consider | Should NOT be granted by default |
| --- | --- | --- |
| Reviewing app policies | Read specific HCL policies, inspect effective capabilities | Root token, modifying all auth methods |
| Managing policies for one service group | Read/create/update assigned ACL policies | Full control across all mounts/namespaces |
| Managing Kubernetes auth roles | Configure role/ServiceAccount bindings in the assigned auth mount | Reading runtime application secrets |
| Administering a KV mount | Configure mount or metadata per responsibility | Accessing all plaintext secrets unnecessarily |
| Administering PKI roles | Configure allowed domains, SANs, TTL, issuer, and issuance flow | Root token for routine operations |
| Token incident response | Look up/revoke relevant tokens within authorized scope | Unlimited root token generation |

Example policy for an **operator assigned to manage a single ACL policy**:

```hcl
# Illustrative privileged-config example; requires admin review before use.
path "sys/policies/acl/orders-api-runtime" {
  capabilities = ["create", "read", "update"]
}
```

Crucial point: **permission to edit an ACL policy is sensitive**, even when scoped to a single file named `orders-api-runtime`. Someone holding that permission can alter the policy contents and change the rights of tokens carrying it. Thus, endpoint scoping must still be paired with content approval workflows, change checks, identity controls, and auditing.

Another example allowing a designated team to manage **one Kubernetes auth role**:

```hcl
path "auth/kubernetes/role/orders-api" {
  capabilities = ["read", "create", "update"]
}
```

Changing `token_policies` inside an auth role changes the **permissions of tokens issued from that role**. That too is a privileged action requiring strict control. Do not confuse this with runtime permission to call `auth/kubernetes/login`.

Other tasks like enabling mounts or modifying auth backends use dedicated administrative APIs; some endpoints are specially protected by Vault and may require `sudo` alongside the relevant capability. **Do not apply the HCL examples above to every administrative right** and never grant `sudo` to a business service just because it saw `403`.

### 5.1. Administer with Separate Identities, Never Application Tokens

Separation works in both directions:

- **Operations tokens** may be allowed to edit role/policy configs without needing to know the plaintext passwords inside an application secret.
- **Application tokens** may be allowed to read the password of a required key without being able to change permissions, alter roles, or expand mounts.

This is the basis of **separation of duties**. An account authorized to read a secret should not also be allowed to rewrite the policy protecting that secret. Conversely, someone reviewing HCL policies does not need to see plaintext secrets.

## 6. Never Arbitrarily Grant Application Tokens Permission to Create New Tokens

Vault exposes token issuance and management APIs under `auth/token/`. A token allowed to create other tokens can become a **delegation pivot or risk amplifier**, depending on the endpoint, caller rights, policy/token-role constraints, and how delegation is controlled.

Common paths:

| Endpoint | Purpose | What to control |
| --- | --- | --- |
| `auth/token/lookup-self` | Token inspects its own metadata | Sensitive token info; self-service right if needed |
| `auth/token/renew-self` | Token requests self-renewal | Subject to renewable/TTL/max TTL |
| `auth/token/revoke-self` | Token revokes itself | Session-termination action; needs re-init handling |
| `auth/token/create` | Create new tokens via token store API | Token-creation rights and assignable policies/constraints |
| `auth/token/create/<role>` | Create token against a defined token role | Use only for explicit delegation designs with strict role constraints |
| `auth/token/roles/<role>` | Manage token roles | Administrative action, not for normal runtime |

Never grant `auth/token/*` or `auth/token/create` to Java services broadly just to handle TTLs. If the session manager needs self-lookup/self-renewal and the default policy lacks those rights, grant **only the exact self-service endpoints**, for example:

```hcl
# Add only if the application genuinely needs these and lacks them already.
path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
```

`renew-self` **does not guarantee** every token can be renewed. A token might be non-renewable, at max TTL, expired, or revoked. The application must have a **re-login** path when needed.

Many Vault tokens receive a `default` policy providing self-service operations by default. However, auth roles or token creation options can disable it. Always check the **effective policies** of the actual token; never assume every workload gets the same baseline utilities.

## 7. How Are Tokens Created, Used, and Terminated?

### 7.1. Application Token Lifecycle

```mermaid
flowchart LR
    A["Workload starts"] --> B["Logs into Vault via auth method"]
    B --> C["Token + policies + TTL"]
    C --> D["VaultTemplate calls allowed APIs"]
    D --> E{"Token near expiration?"}
    E -->|No| D
    E -->|Yes and renewable| F["Renew within bounds"]
    F --> D
    E -->|Cannot renew| G["Re-login via auth mechanism"]
    G --> C
```

A token can lose validity due to:

- TTL expiration.
- Direct revocation or revocation via an associated token management relationship.
- Errors in the auth method, session config, or re-login flow.
- Environment/namespace/client using a different token than expected.

Successful initial token creation does not prove **every subsequent request** uses a valid token. Avoid hand-rolling infinite token caches; use session management suited to your Spring Vault version and chosen auth method.

### 7.2. Administrative Token Lifecycle

An administrative session should have:

1. **Traceable individual identity**: authorized operator or workflow.
2. **Clear scope**: edit only endpoints serving the assigned task.
3. **Appropriate TTL**: avoid indefinitely lived privileged tokens when unnecessary.
4. **Auditing and change review**: every policy, role, or mount change leaves a trail.
5. **Revocation/session end**: token can no longer be used once the task concludes per procedure.

If break-glass/root handling is ever needed, treat it as an exceptional operational procedure with matching controls. Never turn emergency mechanisms into default application credentials.

### 7.3. Token Accessors Differ from Token Values

The **token value** is the credential authenticating requests and must be protected as a secret. A **token accessor** is an identifier supporting token management/lookup/revocation operations without handling the raw token value directly; an accessor **cannot replace** a token when sending normal KV/Transit requests.

Accessors must also be protected and permissioned carefully: accessor-based APIs can allow inspecting or revoking tokens within administrative scope. Never make accessors default public log tags or mistake them for harmless display keys.

## 8. Token TTL Is Not a Dynamic-Secret Lease or Certificate TTL

A service using Spring Vault may simultaneously hold:

- A **Vault token** issued by Kubernetes/AppRole auth.
- **KV v2 secrets** with *versions*.
- **Dynamic database credentials** with a *lease ID* and TTL.
- **PKI certificates** with a certificate expiration date.

| Object | Controlled by | What happens on expiration? |
| --- | --- | --- |
| Vault token | Auth method, token settings, Vault token subsystem | Requests to Vault need a valid token to continue; may renew/re-login per config |
| KV v2 version | KV engine, metadata, CAS, retention, and delete/destroy | Version may remain readable or become unavailable; **does not expire with token TTL** |
| Database dynamic secret | Database secrets engine role, lease TTL, renew/revoke support | Credential can be revoked/invalidated by engine mechanics |
| PKI certificate | PKI role, issuer/CA, certificate TTL | Certificate expires and normally requires re-issuance; not extended by token `renew-self` |

For example, suppose an application token lives 30 minutes while an issued DB credential has a 60-minute lease: **renewing the token does not automatically renew the DB lease**. Likewise, an expired PKI certificate is not refreshed simply because the application still holds a valid token.

For **Transit encryption**, calling `crypto/encrypt/orders-pii` normally does not issue a leased dynamic credential like a database engine. Cryptographic operation rights and Transit key management rights must stay separate regardless of token TTL.

## 9. Verifying Permissions with CLI Using the Exact Identity

First, an administrator identifies mount/engine names, prepares policies, attaches them to auth roles, and loads test secrets in a **test environment**. Checking an application token's capabilities must use a **token obtained from the exact auth method**, never a root token.

### 9.1. Inspecting Policy and Token

```bash
# Administrative command: run only with an identity permitted to manage ACLs.
vault policy write orders-api-runtime orders-api-runtime.hcl
vault policy read orders-api-runtime
```

After the workload logs in via its own auth method, test capabilities in a CLI session carrying the application token:

```bash
# Returns token details if the caller has lookup-self permission.
# Never print output containing sensitive metadata to public CI logs.
vault token lookup

# Expected: read
vault token capabilities app-kv/data/orders-api/runtime

# Expected: update
vault token capabilities crypto/encrypt/orders-pii

# Expected: deny
vault token capabilities app-kv/data/payroll-api/runtime
vault token capabilities app-kv/metadata/orders-api
vault token capabilities sys/policies/acl/orders-api-runtime
vault token capabilities auth/kubernetes/role/orders-api
```

`vault token capabilities` calls a self-inspection capability API, normally available via the `default` policy's self-service rights. If a token is configured without those rights, running the command can be denied at the inspection endpoint itself. In that case, use an administrator-approved evaluation method; **do not grant broad administrative permissions to runtime just to make the check tool run**.

### 9.2. Calling Real Requests

```bash
# Application token reads only the authorized KV v2 key:
vault kv get -mount=app-kv orders-api/runtime

# Negative test: must be denied when list is not granted.
vault kv list -mount=app-kv orders-api
```

A valid GET request requires the key/version to exist. If a negative test only receives `404` because the mount/key is missing, it does not prove the ACL blocked access properly. For boundary tests, provision test resources first and confirm both the **final API path** and status code.

### 9.3. Testing a Narrowly Scoped Administrative Token

Create a test session from an operator identity allowed to edit `sys/policies/acl/orders-api-runtime`. Expect it to read/edit that assigned policy, yet not automatically read `app-kv/data/orders-api/runtime` without matching KV permissions. This proves **configuration management rights** and **plaintext secret reading rights** are distinct groups.

Note that if a token can edit the very policy attached to a workload, it can **indirectly alter workload permissions**. ACL changes require audit/review; you cannot rely solely on the admin account currently lacking KV `read`.

## 10. Spring Vault Authorization Test Matrix

An integration environment should include:

1. A test Vault instance or namespace, KV v2 mount `app-kv/`, and test key `orders-api/runtime`.
2. Transit engine at `crypto/` with key `orders-pii` for dummy data.
3. Auth role `orders-api` carrying a policy allowing only reading that KV key and encrypting via Transit.
4. A test operator identity with a policy managing one isolated config, without the root policy.
5. Two Spring Vault clients/sessions using **two independent identities**.

| Test | `orders-api` application token | Scoped administrative token |
| --- | --- | --- |
| Log in via its own auth method | Succeeds | Succeeds via configured admin method |
| GET `app-kv/data/orders-api/runtime` | Succeeds | Denied unless KV read is granted |
| GET `app-kv/data/payroll-api/runtime` | Denied | Denied if out of scope |
| POST `crypto/encrypt/orders-pii` | Succeeds | Denied unless Transit is granted |
| POST `crypto/decrypt/orders-pii` | Denied | Denied unless decrypt is granted |
| LIST `app-kv/metadata/orders-api` | Denied | Denied unless list is granted |
| POST write `app-kv/data/orders-api/runtime` | Denied | Denied unless KV write is granted |
| Read/edit `sys/policies/acl/orders-api-runtime` | Denied | Succeeds if assigned matching capability |
| Edit `auth/kubernetes/role/orders-api` | Denied | Denied unless assigned auth role management |
| Call Vault after token expires | Denied; session handles re-login | Denied; must establish a fresh valid admin session |

A Java test can define two `VaultTemplate` instances configured with two separate `ClientAuthentication`/session setups. The test must not merely assert "an exception was thrown", but verify the **endpoint denied by ACL**, error type, test fixture state, and effective policies. Never run write/delete tests against production data.

For a runtime using Spring Cloud Vault to load secrets at startup, also verify the application does not request unnecessary extra contexts/profiles—which can trigger `403` errors even when the token is allowed to read its primary key.

## 11. Diagnosing Token and Policy Errors Without Over-Permissioning

| Symptom | Possible cause | Where to check |
| --- | --- | --- |
| Kubernetes/AppRole login fails | Wrong identity, auth mount, role binding, JWT/SecretID | Check auth method config and workload identity |
| Login succeeds, `VaultTemplate` KV GET returns `403` | Token lacks `read` on exact `data/` path, wrong mount, or wrong policy on role | Inspect actual API request, effective policies, and namespace |
| KV read works, `list()` returns `403` | Runtime lacks `list` on `metadata/` | Grant only if business logic genuinely needs key listing |
| Transit encrypt returns `403` | Missing `update` on `crypto/encrypt/orders-pii` | Verify mount/key and specific capability |
| Admin token editing auth role returns `403` | Missing permission on config endpoint, or root-protected endpoint has special rules | Confirm assigned API/role and grant via admin workflow |
| Works with root token, fails with app token | Root masks wrong policy/path | Re-test using exact workload identity |
| Reads initially, then `403` or session error | Token reached TTL, revoked, or renew/re-login failed | Inspect token lifecycle and session manager |
| Request returns `404` or empty | Wrong mount/key, deleted version, resource not created yet | Verify backend state with an appropriate identity |
| Old DB credential stops working | Dynamic lease expired or revoked | Inspect lease, issue/renew credential per engine support |

Practical diagnostic sequence:

1. Identify **which request** failed: login, KV GET/POST, Transit, PKI, or admin endpoint.
2. Identify **which identity/token** actually sent the request and its effective policies.
3. Reconstruct **HTTP method + API path** with exact mount, namespace, and backend version.
4. Check exact capability on that path, including related wildcards or `deny` rules.
5. Check TTL/revocation and resource/backend state.
6. Reproduce with a narrowly scoped token in an integration environment; only update policies based on verified findings.

**Never conclude every `403` is a missing ACL**: an invalid token, wrong auth role, or backend rule can also trigger errors. Likewise, `404` does not prove a request was properly authorized. Evaluate status code, endpoint, and data source state together in context.

## 12. Monitoring and Protecting Credentials

Application tokens and administrative tokens carry different blast radii, yet both require protection:

- **Never store tokens in source control:** keep tokens, SecretIDs, JWTs, and private keys out of `application.yml`, Git, tickets, or docs. Use controlled per-environment credential delivery.
- **Never log secrets:** keep Vault tokens, secret responses, DB passwords, private keys, and sensitive access details out of HTTP traces or public exceptions.
- **Track lifetimes:** alert on tokens nearing expiration and renew/re-login failures; monitor DB leases and certificate TTLs separately.
- **Enable and protect auditing:** track who calls config endpoints, who creates/revokes tokens, who gets denied out of scope, and policy/role changes. Restrict audit log access.
- **Review excess privileges:** periodically audit application tokens for `sudo`, `auth/token/create`, `sys/policies/*`, `sys/mounts/*`, `secret/*`, or unnecessary admin endpoints.
- **Credential incident plan:** maintain procedures to revoke affected tokens, rotate compromised secrets, and re-initialize valid sessions/workloads if leakage is suspected.
- **Separate environments and duties:** never use production tokens in dev/staging; rotation jobs, runtime APIs, and operators each use distinct identities and policies.

ACL policy edits can change effective permissions on tokens already in use. When modifying a policy or auth role, evaluate impact on active sessions and newly issued tokens, test beforehand, roll out carefully, and watch for abnormal spikes in `403` or business failures.

## 13. Practice Exercises

### Exercise 1 — Can a Root Token Be Used to Silence `403`?

A Java service reading `app-kv/data/payment-api/runtime` gets `403`. A colleague suggests putting a root token into the config to avoid writing policies. Which approach do you choose?

<details>
<summary>Suggested answer</summary>

Never use a root token. Verify the workload logs in via an appropriate auth method, check the KV v2 mount, and ensure a policy grants `read` on the exact path `app-kv/data/payment-api/runtime`. Grant least privilege to the application token and verify out-of-scope requests are denied.

</details>

### Exercise 2 — Does a Service Need Permission to Create Other Tokens?

`orders-api` only reads one KV v2 secret and encrypts with Transit. Should `auth/token/create` be granted so the service can mint new tokens whenever its current one nears expiration?

<details>
<summary>Suggested answer</summary>

Not by default. Use session management with `renew-self` where appropriate, or re-login through the original auth method. Only consider token-creation rights if the application is genuinely an intentional delegation component with strict token role/policy constraints.

</details>

### Exercise 3 — Operator Can Edit Policy, Yet Cannot Read Secret

An administrative account is allowed to edit `sys/policies/acl/orders-api-runtime`, yet GET `app-kv/data/orders-api/runtime` is denied. Is this a bug?

<details>
<summary>Suggested answer</summary>

Not necessarily. Permission to modify **ACL configuration** differs from permission to **read secret values**. However, policy-editing capability is highly sensitive because an operator could rewrite the policy to grant access to another token; enforce reviews, auditing, and approval workflows accordingly.

</details>

### Exercise 4 — Root, Service Token, and Batch Token

Which statement is accurate: "Service tokens are strictly for applications", "Batch tokens are always renewable", or "A token's permission level depends on its effective policies"?

<details>
<summary>Suggested answer</summary>

The third statement is accurate. "Service" and "batch" are technical token types, whereas API permissions depend on effective policies, identity, and authentication/authorization rules. Do not equate token type with application vs. administrative purpose.

</details>

### Exercise 5 — Token Still Valid, Yet DB Credential Expired

An application has a Vault token with remaining TTL, yet its dynamic database credential's lease has expired. Should you broaden `auth/token/*` permissions to make the old database user work again?

<details>
<summary>Suggested answer</summary>

No. Token TTL is separate from database leases. Either renew the lease if permitted by the engine or fetch fresh credentials from the right database role and update application connections safely. Changing token ACLs does not extend DB credentials.

</details>

## 14. Pre-Production Token Checklist

1. **Right identities:** do application workloads and human/automated administrators log in with independent identities?
2. **Right auth methods:** does the application use Kubernetes/AppRole/JWT properly without embedding root or admin tokens in code?
3. **Right policies:** does each token hold only required endpoints/capabilities; does KV v2 use `data/` or `metadata/` accurately?
4. **Right token type:** were service/batch/token types chosen for lifecycle needs and auth method support, not by "admin/app" labels?
5. **No excess privileges:** do runtime tokens omit `sudo`, token creation, auth role/policy editing, and mount administration?
6. **TTL and renewal:** does session management handle expired, non-renewable, or revoked tokens with a clean re-login path?
7. **Independent leases:** are dynamic secrets, KV versions, and PKI certificates managed on their own separate lifecycles?
8. **Controlled admin rights:** are policy/role modifications approved and audited, without using root tokens in routine operations?
9. **Positive and negative tests:** can the application call required KV/Transit endpoints while being blocked from out-of-scope secrets and admin APIs?
10. **No leaked credentials:** are tokens, sensitive accessors, SecretIDs, passwords, and private keys absent from Git, CI logs, and API responses?

**Remember:** Application tokens are issued to **perform application work**, whereas administrative tokens are issued to **perform authorized administrative tasks**. Both are governed by Vault authentication, ACL policies, and lifecycles. By drawing that boundary cleanly in Spring Vault, developers can use `VaultTemplate` to access secrets securely while operators manage policies, auth roles, Transit, PKI, and leases without introducing administrative privileges into the Java runtime.
