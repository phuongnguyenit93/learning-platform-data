# Application Authentication with Vault and Secret Access Authorization

> **Chapter:** Spring Vault Map  
> **Scope:** Design how a Spring/Java application proves its identity to HashiCorp Vault, obtains a scoped token, and uses `VaultTemplate`/`VaultOperations` to access only the secrets or operations the workload is permitted to use.

## Learning Objectives

After completing this lesson, you can:

1. Distinguish **authentication**, **authorization**, **workload identity**, **Vault token**, **auth role**, and **policy**.
2. Explain Vault login flows from Kubernetes ServiceAccount/JWT, AppRole, or cloud identity, along with the initial bootstrap problem.
3. Design Vault policies following the **principle of least privilege**, especially for KV v2, Database, Transit, and PKI.
4. Understand where `ClientAuthentication`, `SessionManager`, and `VaultOperations` participate in a Spring application.
5. Read an example workload auth configuration, a Java KV v2 read implementation, and pinpoint authorization errors by API path.
6. Propose approaches for TTL/rotation/revocation management, monitoring, and integration testing—including **negative (denied)** tests.

## 1. A Successful Login Does Not Mean Reading Every Secret

Consider two Spring Boot applications running on Kubernetes:

- `orders-service` needs a payment API key from KV v2 and is allowed to **encrypt** customer data with Transit.
- `fraud-service` needs to **decrypt** a specific data type for fraud review, but does not need the payment API key.

If both share an administrative Vault token, either service having its token compromised exposes the other service's secrets. Vault prevents this when identities and permissions are configured properly.

There are two independent questions:

- **Authentication:** "Is this really the declared workload?" Vault verifies identity proof via an **auth method**, then issues a Vault token according to the role and its constraints.
- **Authorization:** "Is this workload's token permitted to `read` or `update` on the **API path** being called?" Vault checks policies on every request.

~~~mermaid
flowchart LR
    K["orders-service<br/>workload identity"] -->|"Identity proof"| A["Vault auth method<br/>Kubernetes / AppRole / JWT / cloud"]
    A -->|"Valid login"| T["Vault token<br/>TTL + policies"]
    T --> R{"ACL policy:<br/>path + capability?"}
    R -->|"Allowed"| E["Secrets engine<br/>KV / Database / Transit / PKI"]
    R -->|"Denied"| F["HTTP 403<br/>permission denied"]
    E --> O["Response to client"]
~~~

**Spring Vault** helps the Java application send login and operational requests to Vault. The **HashiCorp Vault server** is where authentication, token issuance, policy enforcement, and secrets engine execution occur. The Java library does not grant policy permissions merely because a developer called the right method.

## 2. Concepts in Vault's Identity Model

| Concept | Role | Example |
|---|---|---|
| **Workload identity** | Verifiable identity of a process/pod/job | Kubernetes ServiceAccount `orders-sa` in namespace `commerce` |
| **Auth method** | How Vault verifies initial identity | `auth/kubernetes`, `auth/approle`, JWT, or cloud IAM |
| **Auth role** | Rule mapping a verified identity to token configuration and policies | Role `orders-role` accepting only the designated ServiceAccount/namespace |
| **Vault token** | Credential sent by the client in subsequent Vault calls | Token with TTL and capabilities derived from policies |
| **Policy** | List of ACL paths and allowed/denied actions | `read` a KV v2 key, `update` a Transit encrypt endpoint |
| **Secrets engine** | Component serving data/capabilities once authorization passes | KV, Database, Transit, PKI |
| **Lease** | Lifecycle of an issued dynamic secret when supported by the engine | 15-minute PostgreSQL credentials |
| **Audit device** | Records access/API activity per Vault-side configuration | Controlled audit file/socket and audit storage system |

An **auth method role** is not a **database role**: a Kubernetes role decides which token gets issued and with which policies; a Database secrets engine role decides how credentials are issued to the DB, their lifetime, and their SQL privilege scope.

A **policy** is not a password and is not sent on every request; policies are configured in Vault and attached to the appropriate token/identity. The application sends the token, and Vault evaluates permissions for that token.

### 2.1. Spring Security and Vault Auth Protect Two Different Boundaries

~~~text
End user
    |
    | Access token/session to call REST API
    v
Spring Security --> OrderController --> OrdersService
                                          |
                                          | Workload's Vault token
                                          v
                                     Spring Vault
                                          |
                                          v
                                HashiCorp Vault server
~~~

The end user's JWT decides whether they may view or create orders. `orders-service`'s identity decides which Vault paths the service may access. Never automatically forward an end user's JWT as `X-Vault-Token`, and never treat an application `ROLE_ADMIN` authority as Vault administrative permission.

If per-user Vault authorization is genuinely needed, that is a separate delegation design with explicit identity binding and auditing; it does not happen automatically just by injecting `VaultTemplate`.

## 3. The Bootstrap Problem: Where Does Vault Access Come From?

Putting a Vault root token in `application.yml` only relocates secret storage. Anyone able to read Git, container images, or CI logs can still steal the token, and an overly broad token widens the blast radius of any breach.

A workload-identity design typically follows these steps:

1. Infrastructure supplies identity proof to the workload—such as a ServiceAccount JWT mounted into a pod, or IAM identity metadata.
2. Spring Vault or the integration layer uses that proof to log into the auth method configured on Vault.
3. Vault verifies the proof, role conditions, and trust configuration; if valid, Vault issues a token with TTL and policies.
4. `SessionManager` uses the Vault token for requests to KV/Database/Transit/PKI as configured.
5. Vault continues checking permissions on **every API path**; a valid token can still receive `403` on unauthorized paths.

### 3.1. Common Authentication Methods

| Auth Method | Initial Proof | When Suitable | What Must Be Controlled |
|---|---|---|---|
| **Kubernetes** | Pod's ServiceAccount JWT | Applications running inside Kubernetes | Namespace/ServiceAccount binding, token audience, issuer/TokenReview, TTL |
| **JWT/OIDC** | JWT from a trusted identity issuer | Workloads carrying properly signed/verifiable JWTs | Issuer, JWKS/signing keys, audience, claims bound to role |
| **Cloud IAM** | Cloud platform workload identity | VMs/containers with trusted cloud identity | Trust relationship, role mapping, cloud resource permission scope |
| **AppRole** | Configured `RoleID` and `SecretID` | Jobs/servers outside environments with convenient identity federation | Protecting `SecretID`, TTL/use limits, CIDR, response wrapping if needed |
| **Client certificate** | Client private key/certificate trusted by Vault | PKI and workload certificate distribution exist | Private key protection, CA trust, cert TTL, auth role policy |
| **Pre-issued token** | Vault token | Local practice or tightly controlled operator tooling | Never embed root tokens; enforce short TTL and least privilege |

No method is "automatically secure" if the identity issuer, role mapping, or provisioning channel is loosely configured. Choose based on environment and trust model, not just how few lines of Java are required.

### 3.2. A Kubernetes ServiceAccount Is Workload Identity, Not a DB Password

Example:

~~~text
Kubernetes namespace: commerce
ServiceAccount:       orders-sa
Pod:                  orders-service-...
Vault auth mount:     auth/kubernetes/
Vault auth role:      orders-role
Vault policy:         orders-policy
Vault KV v2 mount:    secret/
Logical KV key:       prod/orders/payment
~~~

A ServiceAccount JWT for `orders-sa` serves as login proof; Vault checks whether role `orders-role` permits that namespace/ServiceAccount. The returned Vault token is used to read API paths under `orders-policy`; the initial JWT is **not** a PostgreSQL password or partner API key.

In modern Kubernetes, projected ServiceAccount tokens can rotate over time, carry an `aud` claim, and have an expiration time. Vault configuration must match the issuer/audience and TokenReview mechanism; clients must read the current token source rather than assuming the file holds an immutable JWT for the pod's entire lifetime.

### 3.3. AppRole Still Has a Secret to Protect

With AppRole, `RoleID` identifies the role and `SecretID` is typically an additional secret credential for login. Hard-coding `SecretID` in source code or container images leaves the identity provisioning problem unsolved. You need a mechanism to protect and deliver `SecretID`, considering response wrapping, TTL, use-count limits, and issuance permissions. AppRole can fit batch jobs or VMs, provided the full bootstrap flow is designed.

## 4. Kubernetes Authentication Flow from Pod to Vault

~~~mermaid
sequenceDiagram
    autonumber
    participant P as orders-service pod
    participant SV as Spring Vault client
    participant V as Vault Kubernetes auth
    participant K as Kubernetes API/identity
    participant ACL as Vault policy + KV v2

    P->>SV: Supplies ServiceAccount JWT
    SV->>V: POST /v1/auth/kubernetes/login<br/>role=orders-role, jwt=...
    V->>K: Verify JWT/TokenReview<br/>per auth configuration
    K-->>V: Identity verification result
    V->>V: Check role SA/namespace bindings
    V-->>SV: Vault token + TTL + policies
    SV->>ACL: GET /v1/secret/data/prod/orders/payment<br/>X-Vault-Token
    alt Token has read on path
        ACL-->>SV: 200 + KV data
    else Token lacks permission or is invalid
        ACL-->>SV: 403 permission denied
    end
    SV-->>P: Result or error for app handling
~~~

Conditions for this diagram to work:

- The Vault server has the Kubernetes auth mount configured with the right Kubernetes API address, trusted certificate, and token verification method for its version.
- Role `orders-role` binds the exact ServiceAccount, namespace, and audience if required by the config/JWT type.
- The workload actually runs under `orders-sa`, has a valid projected token, and has network/TLS connectivity to Vault.
- The role assigns a policy granting only necessary operations; the secrets engine is mounted and holds the expected data.
- The application never logs the ServiceAccount JWT, Vault token, or responses containing secrets.

### 4.1. Example Vault-Side Configuration

Assume the auth method, Kubernetes connection, and KV v2 mount `secret/` have been configured by an administrator, and `orders-policy.hcl` contains a valid policy. Example role assignment:

~~~bash
# Example commands run by an administrator in a test environment.
vault policy write orders-policy orders-policy.hcl

vault write auth/kubernetes/role/orders-role \
  bound_service_account_names=orders-sa \
  bound_service_account_namespaces=commerce \
  policies=orders-policy \
  ttl=1h
~~~

Do not blindly re-run a role command in production: the existing role may use additional `audience`, token parameters, or constraints that must be preserved. When using a ServiceAccount JWT with a Vault-specific audience, configure the token and role audiences to match. This example focuses purely on the **Kubernetes identity → Vault role → Vault policy** relationship.

If the auth method is mounted at a path other than `auth/kubernetes/`, adjust the login path and client configuration to match the actual mount.

## 5. Vault Policies: Which Action on Which API Path?

Vault ACL policies are typically written in HCL, consisting of one or more `path` blocks with `capabilities`. On each request, Vault evaluates the token against permissions on the corresponding API path.

### 5.1. Commonly Used Capabilities

| Capability | Typical Purpose | Example |
|---|---|---|
| `read` | Read data/metadata from read-supporting endpoints | GET a KV v2 secret, GET Database credentials |
| `create` | Create data at creation-supporting endpoints | Create a new key via creation APIs |
| `update` | Write/update or invoke operations via POST/PUT | Transit encrypt/decrypt, PKI issue |
| `delete` | Delete at the corresponding endpoint | Delete via engine API |
| `list` | List keys/paths where supported | KV v2 metadata listing |
| `sudo` | Additional privilege for certain restricted Vault endpoints | Specific administrative tasks; never grant broadly |
| `deny` | Block permissions at a path | Deny access; takes precedence under ACL rules |

Do not infer capabilities solely from the HTTP method name in every case. For example, Transit encrypt is normally invoked with `POST` and requires the `update` capability; always check the endpoint's API documentation and policy rules. `read` on an encrypt path does not grant permission to encrypt.

### 5.2. KV v2: Distinguishing Mount, Logical Key, and ACL Path

Configuration example:

~~~text
Vault address:     https://vault.internal.example:8200
KV v2 mount:       secret/
Logical key:       prod/orders/payment
Java API:          opsForKeyValue("secret", KV_2).get("prod/orders/payment")
HTTP API read:     GET /v1/secret/data/prod/orders/payment
Vault ACL path:    secret/data/prod/orders/payment
HTTP API list:     LIST /v1/secret/metadata/prod/orders/
~~~

A very common mistake: a policy grants `read` on `secret/prod/orders/payment` while the actual KV v2 request targets `secret/data/prod/orders/payment`. Include `data/` properly in the **policy path** or when calling raw HTTP APIs; **do not** add `data/` to the logical key argument of `opsForKeyValue(..., KV_2).get(...)`.

### 5.3. Least-Privilege Policy for `orders-service`

~~~hcl
# Read permission for a single KV v2 key.
path "secret/data/prod/orders/payment" {
  capabilities = ["read"]
}

# Orders can only encrypt with the configured Transit key.
path "transit/encrypt/orders-pii" {
  capabilities = ["update"]
}
~~~

This policy does not grant permission to:

- List KV keys (`list` on `secret/metadata/...`).
- Read secrets belonging to `fraud-service` or other services.
- Write, delete, or destroy KV versions.
- Call `transit/decrypt/orders-pii`.
- Create Vault policies, modify auth methods, or manage root tokens.

If `fraud-service` genuinely needs to decrypt, create a separate role and policy for that workload:

~~~hcl
path "transit/decrypt/orders-pii" {
  capabilities = ["update"]
}
~~~

This establishes a real authorization boundary: compromising `orders-service` does not grant decryption capability unless another path exists in policies, roles, or infrastructure.

### 5.4. Vault Permissions Differ from Target-System Permissions

For the Database secrets engine, a policy letting an application request credentials might be:

~~~hcl
path "database/creds/orders-reader" {
  capabilities = ["read"]
}
~~~

This only lets the application request credentials from engine role `orders-reader`. **SELECT/INSERT/UPDATE privileges inside PostgreSQL** are determined by the Database engine role configuration and SQL grants on the database. Vault policies do not replace target-system access controls.

For PKI, `update` on `pki/issue/orders-client` or `pki/sign/orders-client` allows requesting issuance/signing under that role; identity, SAN/domain constraints, and certificate TTL must still be restricted by the corresponding PKI role.

### 5.5. Wildcards, Listing Rights, and Overly Broad Scopes

Never write by default:

~~~hcl
# ANTI-PATTERN example: granting overly broad permissions to a business service.
path "secret/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}
~~~

A broad policy lets an application read or modify secrets unrelated to its function. Even `list` permission on KV v2 metadata can expose the **names** of sensitive keys. Use explicit paths or intentional subtrees, separate environments and services, and inspect all other policies attached to the token (including `default` if present).

Note: Vault applies specific path-matching, wildcard, and policy precedence rules; `deny` takes precedence when evaluating access. Do not guess effective permissions by looking at a single HCL block in isolation—test permissions using an actual token for each workload.

## 6. How Does Spring Vault Attach Identity and Tokens to HTTP Requests?

In a Spring application, three interfaces/components are worth keeping in mind:

| Spring Vault Component | Role |
|---|---|
| `ClientAuthentication` | Defines how to obtain a Vault token from identity proof |
| `SessionManager` | Supplies tokens to calls and supports token reuse/renewal strategies per implementation |
| `VaultOperations` / `VaultTemplate` | Provides read/write/engine operations via Java APIs and sends requests to Vault |

~~~mermaid
flowchart TB
    B["OrderService<br/>Java business logic"] --> O["VaultOperations<br/>VaultTemplate"]
    O --> S["SessionManager"]
    S --> A["ClientAuthentication<br/>Kubernetes/JWT/AppRole/..."]
    O --> H["HTTP client + TLS"]
    A -->|"Login request when needed"| V["Vault server auth method"]
    V -->|"Token + TTL + policies"| S
    H -->|"GET/POST + X-Vault-Token"| P["Vault policy + secrets engine"]
    P -->|"JSON response or error"| O
~~~

`VaultTemplate` runs inside the application JVM; the Vault server runs in separate infrastructure. The client obtains a token and attaches it to subsequent requests (normally via the `X-Vault-Token` header). Never write tokens into logs, broadly accessible HTTP traces, or user-facing exceptions.

### 6.1. Configuring Kubernetes Auth in Spring Cloud Vault

If a project uses **Spring Cloud Vault** to integrate Vault into Spring Boot's configuration system, an illustrative workload-based configuration is:

~~~yaml
# Illustrative example: requires compatible starter and configured Vault/Kubernetes.
spring:
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-role
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
~~~

Property availability and behavior depend on the Spring Boot and Spring Cloud Vault branches in use. You must still configure CA trust, auth mount path, secret context/mounts, roles, and policies in Vault; a YAML file like this does not create those resources by itself.

Pure **Spring Vault** fits code that calls `VaultOperations` explicitly; **Spring Cloud Vault** specializes in integrating Vault keys into `Environment` and configuration property sources. Spring Cloud Vault builds on Spring Vault's client mechanisms, yet loading and refreshing config does not mean credentials inside datasources or HTTP clients automatically swap when tokens or secrets expire.

### 6.2. Java Example: Accessing KV v2 After the Client Authenticates

Assume the application already has a `VaultOperations` bean using appropriate workload authentication (manually configured or via compatible integration). Business code simply requests the logical key:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OrdersPaymentSecret {

    private final VaultKeyValueOperations kv;

    public OrdersPaymentSecret(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
            "secret", KeyValueBackend.KV_2);
    }

    public String loadApiKey() {
        VaultResponse response = kv.get("prod/orders/payment");
        if (response == null) {
            throw new IllegalStateException("Required payment secret is absent");
        }

        Object value = response.getRequiredData().get("api-key");
        if (!(value instanceof String apiKey) || apiKey.isBlank()) {
            throw new IllegalStateException("Required payment field is absent");
        }
        return apiKey;
    }
}
~~~

`kv.get("prod/orders/payment")` requires `read` on `secret/data/prod/orders/payment` when mount `secret/` is KV v2. Code **does not** gain more permissions than its policy simply because the bean was injected. When Vault denies access, classify the error and verify the auth role/token/path; never add a "fallback" to a root token.

This illustrative code does not include caching, rotation, or protecting the API key inside the partner-facing client. Those responsibilities belong to the application even after Vault grants read access.

### 6.3. Pre-Provisioned Test Token Case

To understand the separation, you can register a `ClientAuthentication` using an externally supplied test token:

~~~java
import java.util.Objects;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;

ClientAuthentication clientAuthentication = new TokenAuthentication(
    Objects.requireNonNull(System.getenv("VAULT_TOKEN")));
~~~

This is a minimal pattern for learning the API, **not a recommended approach for production workloads**. Operators must protect token provisioning; process environments do not encrypt tokens on their own. For Kubernetes/JWT/AppRole/cloud, choose the matching `ClientAuthentication` implementation and verify the API of your deployed Spring Vault version.

## 7. Token Lifecycle and Secret Rotation

A Vault token is issued with specific policies and a TTL. If the token is renewable, the client can renew it within server-permitted limits; if not, or if the token is revoked, the client must have a re-authentication or controlled failure strategy.

| Subject | Where Does Lifetime / Rotation Live? | What the Application Must Handle |
|---|---|---|
| **ServiceAccount JWT/identity** | Kubernetes / identity provider | Read current valid proof; never cache an expired JWT |
| **Vault token** | Vault auth/token, TTL/renewability/policy | `SessionManager` manages token per capability; re-login or fail on revocation |
| **Static KV v2 API key** | KV version and **the API key issuer** | Refresh value used by the app; coordinate revoking old key with partner |
| **Dynamic Database credential** | Database engine/lease and DB | Renew/re-issue when permitted; cycle connection pool |
| **Transit key** | Transit key versions and policies | Plan rewrap/re-encryption, separate encrypt/decrypt permissions |
| **PKI certificate** | PKI role and X.509 validity | Re-issue, swap certificate/private key in TLS context |

In particular, **Vault token TTL differs from Database credential lease TTL**. A `SessionManager` renewing a Vault token does not extend the lifetime of an old DB account used by Hibernate/HikariCP. Spring Vault provides `SecretLeaseContainer` to track/renew/rotate leased secrets when configured, yet application code must still update credentials in the corresponding datasource or client.

### 7.1. Two Session Management Modes

- `SimpleSessionManager` does not schedule lifecycle-based token renewal or revocation like the lifecycle-aware session manager.
- `LifecycleAwareSessionManager` supports login token lifecycles, can schedule renewal when eligible, and handles session shutdown.

Do not assume every token is renewable, every auth method returns tokens with identical properties, or a Spring Vault session can renew forever. Test token expiration, role/policy updates, and scenarios where Vault is unreachable.

### 7.2. Compromised Token or Compromised Workload

When token compromise is suspected, prioritize revoking the token/permissions per incident response procedures, inspecting audit logs, and identifying which secrets the token could read or issue. Revoking a token may impact associated leases, yet static secrets already retrieved or sent to partners can still exist outside Vault. If an API key was read from KV, coordinate **revoking the API key at the issuer**; revoking the Vault token alone does not invalidate that key.

## 8. Common Integration Issues Between Applications and Policies

| Symptom | Area to Check | Hint |
|---|---|---|
| Kubernetes login fails | Vault auth config/role, JWT, Kubernetes identity | Check ServiceAccount, namespace, audience, trust/TokenReview, auth mount |
| Valid token, yet KV read returns 403 | ACL policy on actual path, policies attached to token | KV v2 requires `secret/data/...`; verify `read` capability |
| 403 even after updating policy | Existing token, role mapping, path, or deny policy | Verify which token is actually used, whether policy change applies, effective permissions, and precedence |
| Listing keys denied even though reading works | KV v2 metadata policy | `list` at `secret/metadata/...` is a separate permission; grant only when needed |
| GET secret returns 404 | Mount/logical key, version, KV v1/v2 | Check mount and path; distinguish from 403 |
| Token expired/revoked | TTL, session manager, identity proof | Re-login/renew when valid; never retry forever with a dead token |
| TLS handshake failed | HTTP/TLS/CA trust | Fix truststore and hostname/certificate; never skip TLS verification |
| Transit encrypt denied | Transit capability/path/role | Verify `update` at `transit/encrypt/<key>` and proper payload format |
| Database login with issued credentials fails | Engine DB role, lease TTL, connection pool | Check SQL grants, lease, and credential-replacement strategy |
| Vault timeout/5xx | Network, cluster, auth engine, secrets engine | Timeout, backoff, and bounded retries by operation; never blindly retry credential issuance |

**Do not treat every HTTP 403 as merely a missing policy:** an invalid/expired token or other issue can also result in "permission denied." First verify the client holds a valid token for the right workload, then inspect path/capability/role. Likewise, `404` can mean a missing mount or resource; never substitute an empty string for a required secret just to let business logic keep running.

## 9. Verifying Permissions: Test Both Allowed and Denied Cases

Create a test matrix before writing secret-handling logic:

| Workload | `secret/data/prod/orders/payment` (read) | `secret/data/prod/fraud/config` (read) | Transit encrypt `orders-pii` | Transit decrypt `orders-pii` |
|---|---|---|---|---|
| `orders-service` | **Allow** | Deny | **Allow** | Deny |
| `fraud-service` | Deny | Granted per business need | Deny or as needed | **Allow** if business requires |
| Unbound workload | Deny | Deny | Deny | Deny |

To verify that roles and policies actually hold, run integration tests against a **real Vault server in an isolated test environment** with test tokens and ServiceAccounts/identities and explicitly created mounts/roles/policies. Mocking `VaultOperations` only verifies how Java reacts to results; it does not validate Kubernetes auth, KV v2 policy structure, or server-side permissions.

Tests should cover:

1. **Positive auth:** valid ServiceAccount + namespace + audience logs in and receives a token with expected policies.
2. **Negative auth:** a different ServiceAccount or namespace is denied; tokens with wrong audience/issuer are denied when configured.
3. **Positive authorization:** the authorized role reads the orders KV key and encrypts with Transit.
4. **Negative authorization:** the same token cannot read another service's key, cannot decrypt with Transit, and cannot write/delete KV data.
5. **No excessive `list` rights:** cannot list KV metadata without explicit need and `list` policy.
6. **Token lifecycle:** test expiration/revocation; client handles re-login or bounded failure without leaking tokens.
7. **Secret lifecycle:** for Database credentials or PKI, test lease/certificate expiry and application updates of runtime resources.
8. **Network failure:** Vault timeout, TLS error, Vault 5xx; application fails closed on mandatory secrets and never logs payloads.

### 9.1. Checking Capabilities with Admin Tooling

With a test token carrying the relevant permissions, you can run the Vault CLI:

~~~bash
# Run in a test environment with the token of the right workload.
vault token capabilities secret/data/prod/orders/payment
vault token capabilities transit/encrypt/orders-pii
vault token capabilities transit/decrypt/orders-pii
~~~

The output shows the token's effective capabilities on a specific **API path**, yet it does not replace testing real requests: the auth method, mount/engine, key existence, and target-system permissions/conditions can still cause failures.

## 10. Operations: Protecting Credentials and Observing Access

Apply these principles together:

- **Separated identities:** every service/job has its own workload identity and Vault role; never share root tokens or admin credentials with applications.
- **Small, scoped permissions:** policies match exact paths, capabilities, and environments; restrict wildcards, `sudo`, and unnecessary listing rights.
- **Sensible TTLs:** short-lived Vault tokens sized for the workflow with renewal/re-login strategies; dynamic secrets and PKI maintain their own lifecycles.
- **Verified TLS:** Vault endpoints over HTTPS with CA and hostname checks; never disable certificate verification.
- **No leaks via observability:** never log JWTs, Vault tokens, `VaultResponse` objects containing secrets, private keys, or plaintext; be careful with HTTP debug logging and management endpoints.
- **Auditing and metrics:** enable Vault audit devices per operational requirements; monitor auth failures, `403`s by sanitized service/path, latency, token/lease/cert TTL expirations, and secrets engine errors.
- **Incidents and rotation:** rehearse token revocation, API key rotation at the issuer, DB credential renew/reissue, TLS certificate swaps, and Vault disconnects.

### 10.1. "Vault Unavailable" Scenarios and Fail-Closed Requirements

If Vault is temporarily unavailable, a cached API key may still be valid, though continued use must be governed by business policy and rotation windows. If the application requires Transit to encrypt data before saving it, it must never silently skip encryption due to a Vault timeout. If Database credentials have an expired lease, keeping the old value will not make the account valid again.

Retries must use timeouts, bounded attempt counts, and backoff; credential-creation or state-changing writes may not be idempotent if the server processed the request before the response was lost.

## 11. Practice Scenarios: Spotting Misconfigurations

### Scenario A — Right Role, Wrong Policy Path

Workload `orders-service` succeeds at Kubernetes login. The policy is written as:

~~~hcl
# Wrong if mount secret/ is KV v2 and data needs to be read.
path "secret/prod/orders/payment" {
  capabilities = ["read"]
}
~~~

However, the Java call `opsForKeyValue("secret", KV_2).get("prod/orders/payment")` needs `read` on `secret/data/prod/orders/payment`. Conclusion: the auth role may be right, yet the **ACL path does not match the API request**. Fix the policy for the exact endpoint rather than granting `secret/*`.

### Scenario B — One Token Shared Across Multiple Services

`orders-service` and `fraud-service` share a token from a deployment environment variable that can read all production secrets. When `orders-service` is compromised, the attacker obtains `fraud-service`'s secrets. The fix is to separate ServiceAccounts, roles, policies, and TTLs, restrict token issuance paths, and audit/rotate copies of secrets that could have been read—not merely renaming the variable.

### Scenario C — Token Renewed, Yet Database Cannot Connect

`LifecycleAwareSessionManager` successfully renews the Vault token, yet dynamically issued Database credentials reached their lease limit. The application still keeps HikariCP using the old credentials. The solution belongs to the **dynamic secret and connection pool** lifecycle, not adding another Vault token renewal loop.

### Scenario D — Wanting "Encrypt Only, No Decrypt"

`orders-service` only needs to write ciphertext. A policy granting only `update` on `transit/encrypt/orders-pii` is the right starting point. `fraud-service` needs to decrypt, so it must have its own identity, role, and policy for `transit/decrypt/orders-pii`. Both go through Vault auth, yet hold different permissions.

## 12. Takeaways and Self-Check Questions

With Spring Vault, the core relationship chain is:

~~~text
Workload identity
  -> Auth method + role
  -> Vault token (TTL, policies)
  -> VaultOperations / VaultTemplate
  -> API path + capability checked at the Vault server
  -> Secrets engine
  -> Application uses the result and manages its lifecycle
~~~

For a Java application to access Vault securely, **workload authentication**, **authorization on the exact path**, and **handling secrets after retrieval** must all be right. Spring Vault handles communication and sessions, while the Vault server enforces policies; the target system still governs permissions for credentials the application receives.

Answer these for yourself:

1. Why does Spring Security authenticating an end user successfully not mean the workload can read a KV key in Vault?
2. How do an auth method, auth role, Vault token, and ACL policy relate to each other?
3. Given KV v2 mount `secret/` and logical key `prod/orders/payment`, what is the policy path for reading data? Is the path for listing keys different?
4. When should you choose Kubernetes auth, AppRole, or a cloud identity method? Where does the bootstrap secret reside for each?
5. Does a token with `read` permission on KV automatically get permission to call Transit encrypt? Why or why not?
6. Does revoking a Vault token automatically invalidate a static API key already leaked to a third party?
7. Which negative tests prove that `orders-service` cannot read another workload's secrets or decrypt data?

## Official Documentation

- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — VaultTemplate and VaultOperations](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html)
- [HashiCorp Vault — Authentication](https://developer.hashicorp.com/vault/docs/auth)
- [HashiCorp Vault — Kubernetes Auth Method](https://developer.hashicorp.com/vault/docs/auth/kubernetes)
- [HashiCorp Vault — AppRole Auth Method](https://developer.hashicorp.com/vault/docs/auth/approle)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens)

> **Example Limitations:** Mount names, roles, ServiceAccounts, paths, and TTLs are illustrative assumptions for learning. Authentication/session setup and role parameters depend on your versions of Spring Vault, Spring Cloud Vault, Vault, and Kubernetes environment. Before using in a real system, verify against version-matched documentation, test permissions with the workload's actual token, and test denied cases as well.
