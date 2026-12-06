# Auth Method Roles and Secrets Engine Roles in Spring Vault

In HashiCorp Vault, the word **role** appears in multiple places. A **Kubernetes auth role** might be named `orders-api`, a **database secrets engine role** might be named `orders-readonly`, and a **PKI role** might be named `orders-client`. All of them are "roles", yet **they are not interchangeable**: an auth method role defines *which workload can log in and what kind of token it receives*; a secrets engine role defines *what kind of secret, credential, or certificate the engine may issue when an authorized request reaches it*.

The bridge between these two role types is the **Vault token and ACL policy**. A Java workload using **Spring Vault** logs in through an auth method, obtains a policy-bearing token, and uses that token to call KV, database, Transit, or PKI endpoints. Vault evaluates permissions on the API path before the secrets engine enforces its business rules. Therefore, **logging in via an auth role does not mean you can use every role in a secrets engine**.

This lesson belongs to the **Access Control** chapter of the **SPRING_VAULT** module. We will compare both role types with Kubernetes/AppRole, database dynamic credentials, and PKI certificates; practice policies, `VaultTemplate` calls, token/lease lifecycles, error handling, monitoring, and integration testing.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **auth role**, **ACL policy**, **token**, and **secrets engine role** by their exact responsibilities.
- Explain why sharing the same name `orders-api` does not automatically link two roles across two mounts.
- Understand how Kubernetes auth or AppRole binds a workload to issue a token with specific policies.
- Understand how a database role governs dynamic credential creation and a PKI role constrains issued certificates.
- Write policies targeting `db-prod/creds/<role>` and `pki-int/issue/<role>`, instead of granting administrative access to `roles/`.
- Use `VaultTemplate` to invoke the right secrets engine and distinguish token TTL, database credential leases, and certificate TTLs.
- Verify both allowed and denied cases; classify authentication, authorization, and engine-level validation errors.

## 2. Two Role Types Operate at Two Different Stages

Suppose an e-commerce system deploys service `orders-api` in Kubernetes. Operations configures:

- Kubernetes auth mount: `auth/kubernetes/`.
- Kubernetes auth role: `orders-api-prod`.
- Database secrets engine mount: `db-prod/`, with role `orders-db-ro`.
- PKI secrets engine mount: `pki-int/`, with role `orders-client`.
- KV v2 mount: `app-kv/`, with secret `orders-api/runtime`.

```mermaid
flowchart TD
    A["orders-api Pod / ServiceAccount"] -->|"JWT + role=orders-api-prod"| B["auth/kubernetes/login"]
    B -->|"Valid identity binding"| C["Vault token + orders-api-runtime policy"]
    C --> D{"ACL checks API path/capability"}
    D -->|"read: db-prod/creds/orders-db-ro"| E["Database secrets engine"]
    D -->|"update: pki-int/issue/orders-client"| F["PKI secrets engine"]
    D -->|"read: app-kv/data/orders-api/runtime"| G["KV v2"]
    D -->|"Missing permission"| H["403 permission denied"]
    E --> I["DB role: user-creation SQL, DB privileges, lease TTL"]
    F --> J["PKI role: domains, SANs, cert TTL"]
```

| Component | Definition | Question answered |
| --- | --- | --- |
| **Auth method** | Authentication backend such as Kubernetes, AppRole, JWT/OIDC | Where does the workload present login proof? |
| **Auth role** | Configuration under an auth method, containing identity bindings and token policy/TTL | Which workload may use this role to log in and what token does it get? |
| **Vault token** | Credential issued by Vault, carrying effective policies and lifecycle | Which identity/permissions does the current caller hold? |
| **ACL policy** | `path` and `capabilities` rules | Which API endpoint can the caller invoke, and with what operation? |
| **Secrets engine role** | Business configuration inside each engine, such as database or PKI | Once called, under what rules does the engine issue credentials/certificates? |

Notice that a **secrets engine role is not an ACL policy**. A database role may define a read-only PostgreSQL account, yet that does not grant Vault `read` permission to the Java token. Conversely, ACLs may allow calling `db-prod/creds/orders-db-ro`, yet the database engine can still fail if the database is unconfigured, provisioning SQL errors out, or backend connectivity drops.

## 3. Auth Role: Binding Workloads and Token Policies

An auth role lives inside an **authentication method**, so it must be read under the auth method's mount. If Kubernetes auth sits at `auth/kubernetes/`, the role has the administrative path:

```text
auth/kubernetes/role/orders-api-prod
```

That role is **not** a "secret-reading gate". It governs who may use the auth method's login path and the properties of issued tokens.

### 3.1. Kubernetes Auth Role

Illustrative example of a role binding ServiceAccount `orders-api` in namespace `production`:

```bash
# Administrative command in a test environment; assumes auth mount is configured.
vault write auth/kubernetes/role/orders-api-prod \
  bound_service_account_names=orders-api \
  bound_service_account_namespaces=production \
  token_policies=orders-api-runtime \
  token_ttl=30m
```

Key attributes:

| Attribute | Role |
| --- | --- |
| `bound_service_account_names` | Restricts which Kubernetes ServiceAccounts may use the auth role |
| `bound_service_account_namespaces` | Restricts the matching Kubernetes namespaces |
| `token_policies` | Policies attached to tokens issued after successful login |
| `token_ttl` | Initial lifetime requested for the token, subject to Vault's effective limits |

Depending on deployment, roles and auth methods may enforce additional constraints such as audience, max TTL, or token properties. JWT, issuer, and Kubernetes TokenReview validation depend on the actual Kubernetes auth setup.

Conceptual login flow:

```text
POST /v1/auth/kubernetes/login
{
  "role": "orders-api-prod",
  "jwt": "<ServiceAccount JWT>"
}
        ↓
Vault checks JWT + role bindings
        ↓
Vault token with policy "orders-api-runtime"
```

**Do not get confused:** The workload does not yet have a Vault token when making the login request, so logging in via an auth method does not require the token to already hold ACL `read` on `auth/kubernetes/role/orders-api-prod`. The `auth/kubernetes/role/...` path is the **role configuration admin endpoint**, not an endpoint the service must read to log in.

### 3.2. AppRole Also Has Auth Roles

If a workload runs outside Kubernetes, AppRole can use a RoleID and SecretID pair (with appropriate protection). An AppRole named `orders-batch` is managed at:

```text
auth/approle/role/orders-batch
```

Login typically occurs at:

```text
POST /v1/auth/approle/login
{
  "role_id": "<redacted>",
  "secret_id": "<redacted>"
}
```

RoleID/SecretID are **login credentials**, not credentials issued by a database engine. AppRole can specify token policies, TTL, usage limits, or SecretID constraints. ACL policies are still required to grant access to secrets engines after login.

An **auth role is not the entire ACL**. If an auth role attaches the wrong policy name or the workload logs into the wrong role, a valid token can be issued that still lacks permission to call the desired endpoint.

## 4. Secrets Engine Role: Defining an Engine's Output

In a secrets engine, a "role" is usually a **business configuration for generating secrets**. Specific meaning depends on the engine type: a database role describes dynamic credentials to generate; a PKI role describes certificate attributes that may be issued. KV v2 only reads/writes keys, so it **has no secret-issuing role concept like database or PKI**; Transit typically grants key operations via cryptographic endpoints rather than a shared PKI/database role model.

### 4.1. Database Role: Issuing Dynamic Credentials from a Permission Template

Suppose the database secrets engine is mounted at `db-prod/`. Administrators configure the PostgreSQL connection and create database role `orders-db-ro`. That role can specify:

- Which database connection to use, e.g., a config named `orders-postgres`.
- SQL statements creating a dynamic account when a caller requests credentials.
- Privileges of the created SQL user, such as `SELECT` only on approved tables.
- Default and maximum lease TTL for the credential.
- How to revoke/drop the user or revoke privileges when the lease is revoked/expires, per backend setup.

Endpoints to distinguish:

```text
Administer role config:
  db-prod/roles/orders-db-ro

Fetch dynamic credentials:
  db-prod/creds/orders-db-ro
```

When the application needs credentials, it calls:

```text
GET /v1/db-prod/creds/orders-db-ro
```

Appropriate ACL for the application:

```hcl
path "db-prod/creds/orders-db-ro" {
  capabilities = ["read"]
}
```

Do not grant `read`/`update` on `db-prod/roles/orders-db-ro` to runtime just so it can fetch credentials. The `roles/` path is for **viewing or changing the role definition**, whereas `creds/` is the endpoint that **issues credentials**.

Illustrative abbreviated response with password redacted:

```json
{
  "lease_id": "db-prod/creds/orders-db-ro/<lease-id>",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v-orders-ro-<generated>",
    "password": "<redacted>"
  }
}
```

The `renewable` value is purely illustrative: leases may or may not be renewable depending on plugin, role, and backend configuration. This lifetime belongs to the **dynamic credential** and is **separate** from the lifetime of the Vault token used to call the endpoint.

> **A database role is not a fixed database user.** Vault typically creates a new user from the template upon requests to `creds/<role>`. Final SQL permissions are enforced by the database; Vault ACLs only decide who can ask Vault to issue those credentials.

### 4.2. PKI Role: Constraining Certificates That Can Be Requested

Suppose the PKI secrets engine is mounted at `pki-int/`. Operations configures PKI role `orders-client` to issue mTLS certificates for services in an approved internal domain.

```text
Administer PKI role config:
  pki-int/roles/orders-client

Request certificate issuance:
  pki-int/issue/orders-client
```

A PKI role can define allowed domains, subdomains, SAN types, maximum certificate lifetime, and other certificate attributes. Illustrative administrative command (assuming CA/issuer is properly configured):

```bash
# Run only in an authorized administrative or integration environment.
vault write pki-int/roles/orders-client \
  allowed_domains=svc.internal \
  allow_subdomains=true \
  max_ttl=8h
```

A workload requesting a certificate via this role uses:

```text
POST /v1/pki-int/issue/orders-client
{
  "common_name": "orders-api.svc.internal",
  "ttl": "1h"
}
```

Token ACL:

```hcl
path "pki-int/issue/orders-client" {
  capabilities = ["update"]
}
```

Here, `update` does not mean "edit the PKI role". It is the capability Vault normally requires to **POST issue a certificate**. The ACL only allows calling the `issue/` endpoint for the specified role; the PKI role continues checking subject/SAN/TTL and issuance rules.

No permission to read/edit `pki-int/roles/orders-client` is required to call `issue/orders-client`. Nor does the workload automatically gain CA administration rights, permission to edit other roles, or permission to revoke others' certificates.

### 4.3. Other Engines Can Also Have "Roles"

Some secrets engines such as AWS, SSH, or cloud providers also have a role concept, yet their configuration and issuance endpoints **differ** from database/PKI. Never assume "every secrets engine has `creds/<role>`" or "every role is invoked via POST `issue/<role>`".

Check the exact API docs for the engine and Vault version in use, verify the **actual mount**, business endpoint, HTTP method, and required capability before writing a policy.

## 5. Comparison Table for Design Reviews

| Question | Role at auth method | Role at secrets engine |
| --- | --- | --- |
| Where does it live? | Under `auth/<mount>/role/<name>` or the auth method's own layout | Under `<engine-mount>/roles/<name>` or the corresponding config endpoint |
| Who configures it? | Team managing workload identities/authentication | Team administering secrets engines/DB/PKI |
| Primary purpose? | Define login conditions and Vault token properties | Define how dynamic credentials, certificates, or secrets are issued |
| When does it apply? | When a workload logs in or acquires a token via the auth method | Once a request is authorized to hit the engine endpoint and the engine executes |
| Output resource? | Vault token with policies/TTL | DB username/password with lease, or certificate/key with TTL |
| Directly grants KV `read`? | No; only via ACL policies attached to the token | No; an engine role never grants KV ACLs either |
| Is the role name globally unique? | No; scoped by auth mount and namespace | No; scoped by engine mount and namespace |
| Requires admin rights to modify? | Yes, on the auth method's config endpoint | Yes, on the secrets engine's config endpoint |

**An ACL policy is the connecting layer, not a third kind of role.** A single policy may allow multiple paths, yet least privilege requires including only business permissions the workload genuinely needs.

## 6. Common Pitfall: Same Role Name, Completely Independent

Suppose a system has:

```text
auth/kubernetes/role/orders-api
db-prod/roles/orders-api
pki-int/roles/orders-api
```

The trailing name `orders-api` is identical, yet these three objects **live on different mounts, serve different purposes, and belong to different APIs**:

- `auth/kubernetes/role/orders-api` may bind a ServiceAccount to issue Vault tokens.
- `db-prod/roles/orders-api` defines SQL privileges/TTL for dynamic database credentials.
- `pki-int/roles/orders-api` constrains which certificates can be issued.

Even an auth role named `orders-api` can issue tokens **without** permission to read `db-prod/creds/orders-api`. Conversely, a workload using an auth role named `payments-api` could be granted `read` on database role `orders-api` if its ACL policy allows it—which would likely be an authorization misconfiguration. **Role names are neither a linking mechanism nor a security boundary**; control resides in identity bindings, token policies, API paths, and engine rules.

Common anti-patterns:

```hcl
# WRONG PURPOSE: reading auth role config does not grant DB credential access.
path "auth/kubernetes/role/orders-api" {
  capabilities = ["read"]
}

# WRONG PURPOSE: reading database role definition does not issue username/password.
path "db-prod/roles/orders-db-ro" {
  capabilities = ["read"]
}
```

If the service only needs to fetch database credentials, the right policy is:

```hcl
path "db-prod/creds/orders-db-ro" {
  capabilities = ["read"]
}
```

Likewise, to issue certificates, `update` is needed on `pki-int/issue/orders-client` rather than permission to edit `pki-int/roles/orders-client`.

## 7. Designing a Least-Privilege Spring Vault Flow

Example design for workload `orders-api` with three requirements:

1. Read runtime configuration from KV v2.
2. Fetch read-only dynamic database credentials.
3. Request an mTLS certificate from an admin-restricted PKI role.

Corresponding permissions:

```hcl
# orders-api-runtime.hcl

# KV v2 mount "app-kv"; service reads only one secret.
path "app-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}

# Database secrets engine mount "db-prod"; fetch credentials only via RO role.
path "db-prod/creds/orders-db-ro" {
  capabilities = ["read"]
}

# PKI mount "pki-int"; request certificates only via dedicated role.
path "pki-int/issue/orders-client" {
  capabilities = ["update"]
}
```

This policy grants no administrative paths:

```text
auth/kubernetes/role/*
db-prod/roles/*
db-prod/config/*
pki-int/roles/*
pki-int/config/*
sys/policies/acl/*
```

If PKI issuance only runs in a separate job/sidecar, move `pki-int/issue/orders-client` onto **that component's token** instead of keeping it on the runtime service. If a workload is compromised, policy boundaries restrict what secrets or certificates can be issued.

### 7.1. Java Code Using `VaultTemplate`

Assuming Spring Vault has configured `VaultTemplate` and `ClientAuthentication` appropriate for Kubernetes/AppRole in the environment. Java example:

```java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public final class OrdersVaultService {

    private final VaultTemplate vaultTemplate;
    private final VaultKeyValueOperations kv;

    public OrdersVaultService(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
        this.kv = vaultTemplate.opsForKeyValue(
                "app-kv", KeyValueBackend.KV_2);
    }

    public Map<String, Object> runtimeConfig() {
        VaultResponse response = kv.get("orders-api/runtime");
        return requireData(response, "orders runtime config");
    }

    public Map<String, Object> newReadOnlyDbCredentials() {
        // GET /v1/db-prod/creds/orders-db-ro
        VaultResponse response = vaultTemplate.read(
                "db-prod/creds/orders-db-ro");
        return requireData(response, "dynamic database credentials");
    }

    public Map<String, Object> issueClientCertificate() {
        // POST /v1/pki-int/issue/orders-client
        VaultResponse response = vaultTemplate.write(
                "pki-int/issue/orders-client",
                Map.of(
                        "common_name", "orders-api.svc.internal",
                        "ttl", "1h"));
        return requireData(response, "PKI client certificate");
    }

    private static Map<String, Object> requireData(
            VaultResponse response, String label) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no data for " + label);
        }
        return response.getData();
    }
}
```

**Never** write code calling `auth/kubernetes/role/orders-api-prod` expecting a token; configuring auth roles is strictly administrative. In real code, Spring Vault's session authentication handles login, while `read(...)`/`write(...)` methods use the client-managed Vault token.

The example focuses on API mapping. In production, dynamic credentials and PKI private keys must be stored/consumed inside secure components, never logged, never exposed on public APIs, and wired into proper renew/revoke or re-issuance flows. When using Spring Vault's specialized database/PKI APIs, response handling and lease management may be supported at a higher abstraction level.

### 7.2. One Login Is Not One Credential Issuance

Logging into Vault yields a **Vault token**. Each `GET db-prod/creds/orders-db-ro` call can issue a **new set of dynamic DB credentials** with its own lease ID/TTL, depending on database engine settings. Each `POST pki-int/issue/orders-client` request can issue a **new certificate** with its own TTL.

Never design an application assuming "having a Vault token means I already have a DB username/password and certificate". The client must call the appropriate endpoint to obtain the needed artifacts, cache/rotate responsibly, and track each lifecycle separately.

## 8. Distinguishing Token TTL, Dynamic-Secret Leases, and Certificate TTL

| Artifact | Who issues it? | Related configuration | Lifecycle |
| --- | --- | --- | --- |
| **Vault token** | Auth method/role and Vault token subsystem | Auth role, token policies, TTL, max TTL, renewable | Once expired/revoked, Vault requests no longer authenticate |
| **DB dynamic credential** | Database secrets engine via database role | User create/revoke SQL, default/max lease TTL, database config | Credential has a lease ID; renewable/revocable as backend allows |
| **PKI certificate** | PKI secrets engine via PKI role | Domain/SAN, max TTL, issuer/CA, and issue parameters | Certificate expires at `notAfter`; typically needs **re-issuance** rather than DB-style lease renewal |
| **KV v2 secret version** | KV engine after data writes | `data/`, `metadata/`, retention/CAS | Content revision; not a leased dynamic credential |

Misconceptions that easily cause bugs:

- A **live token** does not guarantee an old DB credential's lease is still valid.
- **Renewing a token** does not automatically extend a database lease or a PKI certificate.
- **Changing an auth role** affects tokens issued afterward; it does not immediately revoke all previously issued credentials/leases.
- **Changing a database/PKI role** affects subsequent issuances; do not assume it immediately alters SQL privileges of an already-issued user or the contents of an already-signed certificate.
- **Changing an ACL policy** can affect API permissions of active tokens; test and monitor rollouts instead of assuming a fresh login is always required before changes take effect.

When designing a system, only request lease or token renew/revoke permissions if a component genuinely performs that task; identify exact endpoints, capabilities, and TTL bounds per current APIs. Never attach `auth/token/*` or `sys/leases/*` broadly to every service.

## 9. Error Clues: Auth Role or Secrets Engine Role?

A service receiving an error does not mean both roles need changing. Identify **which request failed**:

| Symptom | Primary suspect | How to check |
| --- | --- | --- |
| Kubernetes login rejected | Wrong auth mount, ServiceAccount/namespace, JWT/audience, auth role | Inspect bindings of `auth/kubernetes/role/orders-api-prod` and auth logs |
| Login succeeds, yet `GET db-prod/creds/orders-db-ro` returns `403` | Token lacks `read` on exact `creds/<role>`, wrong mount in policy, or invalid token | Check effective policies, API path, TTL |
| Login succeeds, yet reading `db-prod/roles/orders-db-ro` returns `403` | Caller is not permitted to read role config | Usually **expected** for runtime; do not grant |
| `GET db-prod/creds/...` passes ACL, yet backend errors | Database connection, role definition, user-creation SQL, or engine limits | Inspect engine/audit errors with operations; do not open ACLs blindly |
| PKI issue returns `403` | Missing `update` on `pki-int/issue/orders-client` or wrong path | Check token capability on the issue endpoint |
| PKI issue rejected due to common name/SAN/TTL | PKI role disallows requested attributes | Adjust request or role via admin review |
| KV v2 read returns `403` | Missing `read` at `app-kv/data/orders-api/runtime` | Verify mount, `data/`, and token |
| DB user expires while token is still alive | Database lease TTL differs from token TTL | Implement credential renewal/re-issuance |
| Certificate expires even though DB credentials still work | Certificate TTL is independent of DB leases | Re-issue certificate per lifecycle workflow |

Do not jump to conclusions from HTTP status codes alone. `403` usually indicates an authentication/authorization issue, though some backends or APIs also enforce internal permissions, state, and rules; `404` may involve a missing path/role; `400` may stem from payload, SQL, or PKI role constraints. Base conclusions on **path, operation type, token, audit logs, and backend response**.

## 10. Checking Roles and Effective Permissions via CLI

Before checking, confirm the actual mount names and namespace/cluster. The following commands to read role definitions require an **operations identity authorized to view roles**; never grant these permissions to runtime services:

```bash
# Used by authorized administrators/diagnostic accounts.
vault read auth/kubernetes/role/orders-api-prod
vault read db-prod/roles/orders-db-ro
vault read pki-int/roles/orders-client
```

After attaching the policy to the auth role and logging in as the **actual workload**, check capabilities on **business endpoints**:

```bash
# Token here is a test workload token, not a root token.
vault token capabilities app-kv/data/orders-api/runtime
vault token capabilities db-prod/creds/orders-db-ro
vault token capabilities pki-int/issue/orders-client

# Administrative paths must be denied.
vault token capabilities auth/kubernetes/role/orders-api-prod
vault token capabilities db-prod/roles/orders-db-ro
vault token capabilities pki-int/roles/orders-client
```

Expected results for `orders-api-runtime.hcl`:

| API path | Expected capability |
| --- | --- |
| `app-kv/data/orders-api/runtime` | `read` |
| `db-prod/creds/orders-db-ro` | `read` |
| `pki-int/issue/orders-client` | `update` |
| `auth/kubernetes/role/orders-api-prod` | `deny` |
| `db-prod/roles/orders-db-ro` | `deny` |
| `pki-int/roles/orders-client` | `deny` |
| `db-prod/creds/payroll-admin` | `deny` |

`vault token capabilities` reports effective permissions at a path, though the check command itself may require the token to be allowed to call the self-capability lookup API (usually via the `default` policy). If the `default` policy is excluded and the token lacks that permission, use an evaluation method authorized by administrators; **do not grant administrative permissions to a service just to make a diagnostic command work**.

Only then run **real requests** against test data/engines, for example:

```bash
# Run with a test workload token.
vault kv get -mount=app-kv orders-api/runtime

# Issue new credentials from a database role prepared in the integration environment.
# This command can create a new DB user/lease; manage revocation properly.
vault read db-prod/creds/orders-db-ro
```

Never expose real credentials in CI logs or documentation. When testing PKI issuance, use only an authorized test PKI and protect the private key; issuance can create a certificate that is genuinely trusted within the configured CA scope.

## 11. Spring Vault Integration Test Matrix

To prove the system matches its design, prepare a Vault test instance or integration environment isolated from production:

1. Create an auth role for ServiceAccount `orders-api` with token policy `orders-api-runtime`.
2. Provision KV v2 mount `app-kv` and key `orders-api/runtime` with dummy data.
3. Configure database engine + database role `orders-db-ro` connected to a test database, verifying user creation and revocation SQL execute cleanly.
4. Configure a test PKI CA/issuer + role `orders-client` restricted to domain `svc.internal`.
5. Have the Spring Vault client log in as the restricted workload, never a root token.
6. Test both allowed requests and requests that must be denied.

| Test | Request | Expected | Meaning |
| --- | --- | --- | --- |
| Valid auth login | Kubernetes JWT + role `orders-api-prod` | Token issued | Auth role binds identity properly |
| Auth login wrong ServiceAccount | JWT of an unbound ServiceAccount | No token issued | Auth role prevents impersonation by other workloads |
| Read KV config | GET `app-kv/data/orders-api/runtime` | Succeeds | `read` ACL matches mount/path |
| Fetch RO DB credentials | GET `db-prod/creds/orders-db-ro` | Succeeds; credential has lease when backend supports | ACL and database role work together |
| Fetch disallowed DB role creds | GET `db-prod/creds/payroll-admin` | Denied | Does not grant access to every database role |
| Read/edit database role config | GET/POST `db-prod/roles/orders-db-ro` | Denied by ACL | Runtime cannot administer the engine |
| Request valid certificate | POST `pki-int/issue/orders-client`, valid CN | Succeeds | Issue ACL + PKI role both satisfied |
| Request cert outside role domain | POST `pki-int/issue/orders-client`, invalid CN | Fails due to PKI role constraints | Allowed ACL alone cannot issue arbitrary certificates |
| Attempt to alter auth role | POST `auth/kubernetes/role/orders-api-prod` | Denied | Workload cannot alter how tokens are issued |
| Expired or revoked token | Call endpoint with invalid token | Denied; client handles re-auth cleanly | TTL acts as an independent control layer |

An "ACL denied" test must target **an existing endpoint and resource** to avoid mistaking `404` for a permission error. A "PKI role denied" test must use **a token with issue permission** alongside a payload intentionally exceeding role limits, proving the error stems from certificate rules. For database roles, verify both lease duration and revocation behavior on the test database; do not stop at checking that the API returns a username/password.

### Suggested Java Test Structure

Test setup creates two clients with distinct identities: `ordersClient` carrying `orders-api-runtime` and `limitedClient` permitted only to read KV (hypothetical). Business assertions:

```java
// Illustrative pseudocode; not a standalone runnable test class.
assertNotNull(ordersClient.read("db-prod/creds/orders-db-ro"));
assertNotNull(ordersClient.write(
        "pki-int/issue/orders-client",
        Map.of("common_name", "orders-api.svc.internal")));

assertForbidden(() ->
        limitedClient.read("db-prod/creds/orders-db-ro"));
assertForbidden(() ->
        ordersClient.write(
                "db-prod/roles/orders-db-ro", Map.of()));
```

In real tests, `assertForbidden` must verify the appropriate **authorization error code** rather than accepting any exception. For calls reading database roles that dynamically create credentials, track leases and clean up fixtures at the end of the test. Whenever auth roles or policies change, re-run both positive and negative tests.

## 12. Safe Monitoring and Operations

Different role changes carry different scopes of impact:

- **Auth role:** changes identity bindings or policy/TTL of **issued tokens**. Review with the identity/security operations team; test both valid and invalid ServiceAccount/AppRole logins before rollout.
- **ACL policy:** changes which endpoints a token can call. Test effective capabilities on allowed and denied paths, especially wildcards like `db-prod/*` or `pki-int/*`.
- **Database role:** changes SQL privileges or TTL of **newly issued dynamic credentials**. Review DDL, DB user limits, rotation/revocation behavior, and impact on existing leases.
- **PKI role:** changes allowed subjects/SANs/TTLs for **issued certificates**. Review allowed domains and certificate re-issuance plans; never assume already-signed certificates change automatically.

In application logs and Vault audit logs:

- Record request type, mount/role at an approved level, status code, duration, and correlation ID.
- Track login errors by auth role, `403` counts on `creds/` and `issue/`, credential/certificate issuance latency, lease renew/revoke errors, and certificates nearing expiration.
- Never log JWTs, RoleIDs/SecretIDs, Vault tokens, DB passwords, private keys, PEMs, or secret-bearing responses.
- Alert when a workload attempts out-of-scope roles, such as `orders-api` suddenly calling `db-prod/creds/payroll-admin`.
- Separate role-admin accounts from application identities; manage config changes through review workflows rather than granting engine-config permissions to runtime services.

If a workload receives `403` after logging in successfully, determine whether the request hit a **business endpoint** or a **role configuration endpoint**. Never resolve it by granting `sudo`, a root token, or `path "*"`; those destroy the boundaries you need to protect.

## 13. Self-Check Exercises

### Exercise 1 — Does Successful Login Mean DB Read Access?

Kubernetes auth role `orders-api-prod` issues tokens with a policy containing only:

```hcl
path "app-kv/data/orders-api/runtime" {
  capabilities = ["read"]
}
```

The database engine already defines role `orders-db-ro`. Can the application read `db-prod/creds/orders-db-ro`?

<details>
<summary>Suggested answer</summary>

No. Successful login only yields a Vault token; the existence of a database role does not add ACLs. `read` must be granted on the exact path `db-prod/creds/orders-db-ro` if the workload genuinely needs dynamic credentials.

</details>

### Exercise 2 — Confusing `roles/` and `creds/` Paths

A policy grants `read` on `db-prod/roles/orders-db-ro`. Can the service retrieve a username/password via `VaultTemplate.read("db-prod/creds/orders-db-ro")`?

<details>
<summary>Suggested answer</summary>

No, unless the token has another policy permitting it. `roles/<name>` is the database role configuration path, while `creds/<name>` is the credential-issuing endpoint. Granting read access to a role definition does not grant access to read dynamic credentials.

</details>

### Exercise 3 — PKI Role Domain Restrictions

A token has `update` on `pki-int/issue/orders-client`. The PKI role only allows names under `svc.internal`. Can it request a certificate for `admin.example.com`?

<details>
<summary>Suggested answer</summary>

No, if that name falls outside the role's constraints. The ACL only allows calling the endpoint; the PKI role still enforces domain/SAN/TTL and other rules. Re-logging in or adding `sudo` will not fix a disallowed-domain request.

</details>

### Exercise 4 — Three Roles Sharing the Same Name

Vault has `auth/kubernetes/role/reporting`, `db-prod/roles/reporting`, and `pki-int/roles/reporting`. Does a workload using Kubernetes role `reporting` automatically get to use the two similarly named secrets engine roles?

<details>
<summary>Suggested answer</summary>

No. Role names are independent across mounts and engine types. ACLs must explicitly allow the relevant business endpoints such as `db-prod/creds/reporting` or `pki-int/issue/reporting`, after which each secrets engine still applies its own restrictions.

</details>

### Exercise 5 — Token TTL vs. Lease

An application just renewed its Vault token successfully, yet the previously issued database credential's lease has expired. Can it keep using the old credential because the token is still valid?

<details>
<summary>Suggested answer</summary>

Never assume that. Vault token TTL and database leases have separate lifecycles. The application must renew the lease if permitted by the engine or fetch fresh credentials, then update database connections safely. Renewing a token does not renew the DB user.

</details>

## 14. Checklist for Distinguishing Both Role Types

Before deploying a Spring Vault workload, answer:

1. **Which auth method?** Kubernetes, AppRole, or another mechanism—under which mount and namespace?
2. **Which auth role?** Does the workload have the right ServiceAccount/namespace or RoleID/SecretID; have the bindings been tested?
3. **What does the token carry?** Which policies, what TTL/renewable settings, and are there extra policies granting excess permissions?
4. **Which secrets engine?** KV v2, database, PKI, Transit; what is the actual mount?
5. **Which engine role?** For database/PKI, which credentials/certificates and TTL does the role permit?
6. **Where is the business API?** `db-prod/creds/<role>` or `pki-int/issue/<role>` differs from administrative `roles/<role>`.
7. **Does the ACL match endpoint and capability?** `read` for DB creds, `update` for PKI issue, `read` on KV v2 `data/` when reading secrets.
8. **At which stage did an error occur?** Login, ACL, or engine validation? Were status codes and audit logs cross-checked?
9. **Are lifecycles separated?** Do token TTL, DB leases, and certificate TTL have distinct renew/reissue/cleanup handling?
10. **Were denied paths tested?** Is the workload blocked from accessing other roles or modifying auth/engine roles?

**Remember:** An **auth role** defines *which workload can log in to receive a Vault token*, an **ACL policy** defines *which APIs that token can call*, and a **secrets engine role** defines *what data the engine may issue on a valid request*. Distinguishing these three layers is foundational for using `VaultTemplate` securely, granting least-privilege permissions, and properly handling credential, token, lease, Transit, and PKI issues in Java applications.
